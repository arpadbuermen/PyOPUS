"""
.. inheritance-diagram:: pyopus.design.wc
    :parts: 1

**Worst case analysis (PyOPUS subsystem name: WC)**

Computes the worst case performance of a circuit. Statistical parameters are 
assumed to be independent with zero mean and standard deviation equal to 1. 
""" 

from ..optimizer import optimizerClass
from ..optimizer.base import Plugin, Reporter
from ..misc.debug import DbgMsgOut, DbgMsg
from .sensitivity import Sensitivity, screen
from ..evaluator.performance import PerformanceEvaluator, updateAnalysisCount
from ..evaluator.aggregate import *
from ..evaluator.auxfunc import listParamDesc, paramDict, paramList
from ..evaluator.transform import ParameterTransformation
from ..parallel.cooperative import cOS
from .. import PyOpusError
from ..misc.format import NA
import numpy as np
from pprint import pprint


__all__ = [ 'WorstCase' ] 

def dbgName(wcName, component):
	"""
	Constructs a display name for a component of a measure. 
	"""
	return wcName if component is None else f"{wcName}[{component}]"
	
def fmtF(f, nResult=14, nPrec=5):
	if f is None:
		return f"{'-':>{nResult}s}"
	else:
		return f"{f:>{nResult}.{nPrec}e}"

class StatConstr(object):
	def __init__(self, n, beta, beta0=0.0):
		"""
		Constraint on statistical parameter distance (below beta). 
		
		First *n* parameters are statistical parameters. 
		
		*beta0* is the projected distance of statistical parameters 
		that are not being optimized. 
		"""
		self.n=n 
		self.beta=beta
		self.beta0=beta0
		
	def __call__(self, x):
		return np.array([(x[:self.n]**2).sum()+self.beta0**2-self.beta**2])

class StatConstrJac(object):
	def __init__(self, n, beta, beta0=0.0):
		"""
		Jacobian of statistical parameter constraint. 
		
		First *n* parameters are statistical parameters. 
		
		*beta0* is the projected distance of statistical parameters 
		that are not being optimized. 
		"""
		self.n=n 
		self.beta=beta
		self.beta0=beta0
	
	def __call__(self, x):
		J=2*x
		J[self.n:]=0
		J=J.reshape((1,x.size))
		return J
	
class optReporter(Reporter):
	def __init__(self, nsph, evaluator, wcName, component, lower, beta0=0.0):
		Reporter.__init__(self)
		self.nsph=nsph
		self.evaluator=evaluator
		self.wcName=wcName
		self.component=component
		self.worst=None
		self.hworst=None
		self.lower=lower
		self.beta0=beta0
		
	def reset(self):
		Reporter.reset(self)
		self.worst=None
		self.hworst=None
		
	def __call__(self, x, ft, opt):
		if self.nsph>0:
			dist=((x[:self.nsph]**2).sum()+self.beta0**2)**0.5
		
		# perf=self.evaluator.results[self.wcName]['default']
		perf=next(iter(self.evaluator.results[self.wcName].values()))
		if self.component is not None and perf is not None:
			perf=perf[self.component]
			
		if opt.niter==opt.bestIter:
			self.worst=perf
			if type(ft) is tuple:
				self.hworst=opt.aggregateConstraintViolation(ft[1])
		str = f"iter={opt.niter} perf={fmtF(perf)} "
		if self.nsph>0:
			str += f"dist={NA(dist):e} "
		if self.hworst is not None:
			str += f"hworst={NA(self.hworst):e} "
		str += f"worst={fmtF(self.worst)} "
		if 'step' in opt.__dict__:
			str += f"{NA(opt.step):e} "
		str+=dbgName(self.wcName, self.component)
		DbgMsgOut("WC", str)
		
class evalCollector(Plugin):
	"""
	Collects the values of the performance across iterations. 
	
	The values are stored in the ``history`` member. 
	"""
	def __init__(self, evaluator, wcName, component):
		Plugin.__init__(self)
		self.evaluator=evaluator
		self.wcName=wcName
		self.component=component
		self.history=[]
	       
	def __call__(self, x, ft, opt):
		# self.history.append(self.evaluator.results[self.wcName]['default'])
		hval=next(iter(self.evaluator.results[self.wcName].values()))
		if self.component is not None and hval is not None:
			hval=hval[self.component]
		self.history.append(hval)
	
	def reset(self):
		self.history=[]
		
class wcStopper(Plugin):
	"""
	Stops the algorithm when the angle between -x and the gradient of f 
	becomes smaller than a threshold given by relative tolerance 
	*angleTol* and the constraint function is close enough to *beta* 
	within relative tolerance *ctol*. 
	
	*n* is the number of statistical parameters
	
	*beta0* is the projected distance of statistical parameters 
	that are not being optimized. 
	
	*beta* is the constraint distance. 
	"""
	def __init__(self, constrTol, angleTol, maxStep, name, component, n, beta, beta0=0.0, debug=0):
		Plugin.__init__(self)
		self.constrTol=constrTol
		self.angleTol=angleTol
		self.maxStep=maxStep
		self.debug=debug
		self.name=name
		self.component=component
		self.n=n
		self.beta=beta
		self.beta0=beta0
		
	def reset(self):
		self.it=None
	
	def optimality(self, x, ft, opt):
		if (
			self.constrTol is not None and self.angleTol is not None and 
			opt.xgo is not None and opt.modg is not None and opt.modH is not None and self.n>0
		):
			cdelta=(np.abs(np.array([(x[:self.n]**2).sum()+self.beta0**2])**0.5-self.beta)).item()
			cabstol=self.beta*self.constrTol
			g=(opt.modg.reshape(x.size)+np.dot(opt.modH, (x-opt.xgo).reshape((x.size,1))).reshape(x.size))[:self.n]
			# Use best point
			xv=-x[:self.n]
			l1=(g**2).sum()**0.5
			l2=(xv**2).sum()**0.5
			if l1==0.0 or l2==0.0:
				angle=0.0
			else:
				angle=(np.arccos((g*xv).sum()/l1/l2)*180/np.pi).item()
			return cdelta, angle 
		else:
			return None, None
		
	def __call__(self, x, ft, opt):
		# Tolerance
		cabstol=self.beta*self.constrTol
		
		stop=False
		
		# Check best point
		#cdelta, angle = self.optimality(opt.x, opt.f, opt)
		#if cdelta is not None and opt.step<=self.maxStep and cdelta<cabstol and angle<self.angleTol:
			#stop=True
			#self.it=opt.bestIter
			#self.x=opt.x
		#if self.debug and cdelta is not None:
			#DbgMsgOut("STOP best", f"h={NA(cdelta):.8e} angle={NA(angle):f} {self.name}")
			#if stop:
				#DbgMsgOut("STOP", f"Stopping {self.name} at {opt.niter}")
		#if stop:
			#opt.stop=opt.stop or stop
			#return None
			
		# Check current point
		#cdelta, angle = self.optimality(x, ft, opt)
		#if cdelta is not None and opt.step<=self.maxStep and cdelta<cabstol and angle<self.angleTol:
			#stop=True
			#self.it=opt.niter
			#self.x=x
		#if self.debug and cdelta is not None:
			#DbgMsgOut("STOP current", f"h={NA(cdelta):.8e} angle={NA(angle):f} {self.name}")
			#if stop:
				#DbgMsgOut("STOP", f"Stopping {self.name} at {opt.niter}")
		
		# Check origin
		cdelta, angle = self.optimality(opt.xgo, opt.fo, opt)
		if cdelta is not None and opt.step<=self.maxStep and cdelta<cabstol and angle<self.angleTol:
			stop=True
			self.it=opt.ito
			self.x=opt.xgo
		if self.debug>1 and cdelta is not None:
			DbgMsgOut("STOP origin", f"h={NA(cdelta):.8e} angle={NA(angle):f} {dbgName(self.name, self.component)}")
			if stop:
				DbgMsgOut("STOP", f"Stopping {dbgName(self.name, self.component)} at {opt.niter}")
				
		opt.stop=opt.stop or stop
		return None
	
class WorstCase(object):
	"""
	Performs worst case analysis. 
	
	See :class:`PerformanceEvaluator` for details on *heads*, 
	*analyses*, *measures*, and *variables*. 
	
	*corners* is the dictionary of corner definitions, exactly one 
	corner for every head. These are prototype corners and do not 
	specify any operating or statistical parameters. 
	
	Performance measures that are vectors can also be a subject of 
	worst case analysis. 
	
	Operating parameters are specified with the *opParamDesc* dictionary. 
	This dictionary has parameter name for key and stores parameter 
	property dictionaries. A parameter property dictionary contains 
	entries 
	
	* ``lo`` for lowe bound, 
	* ``hi`` for upper bound, and 
	* ``init`` for the nominal value 
	
	Statistical parameters are specified with the *statParamDesc* 
	dictionary. Parameter name is the key and parameter property 
	dictonaries are the values. A parameter property dictionary contains 
	entries 
	
	* ``distrib`` is a probability density distribution 
	  (see :class:`pyopus.evaluator.distrib.Distribution` class for 
	  details on how to specify a probability density distribution). 
	  
	Statistical parameters are assumed to be uncorrelated. 
	
	Fixed parameters are given by *fixedParams* - a dictionary 
	with parameter name for key and parameter value for value. 
	Alternatively the value can be a dictionary in which case the 
	``init`` member specifies the parameter value. 
	
	If *fixedParams* is a list the members of this list must be 
	dictionaries describing parameters. The set of fixed parameters 
	is obtained by merging the information from these dictionaries. 
	
	Setting *debug* to a value greater than 0 turns on debug messages. 
	The verbosity is proportional to the specified number. 
	
	*beta* is the maximal distance from the origin in the space 
	of statistical parameters. If it is a vector or a list the worst 
	cases corresponding to all values are computed. 
	
	*sigmaBox* is the box constraint on normalized statistical 
	parameters (i.e. normalized to N(0,1)). If not specified it is 
	set to 10 or 2x *beta*, whichever is greater. 
	
	If *linearWc* is set to ``True`` the initial point for 
	statistical parameters is chosen using linear worst case 
	analysis. Otherwise the initial point is at the origin. 
	
	If *alternating* is set to ``True`` the worst case is computed by 
	alternating optimizations in the operating and statistical 
	parameter space. 
	
	*maxPass* is the maximum number of algorithm passes (main 
	optimization runs). For ``None`` the number of passes is not limited. 
	
	*wcStepTol* specifies the step tolerance for the optimization 
	in the space of operating parameters. 
	
	*stepTol* is the step tolerance for stopping the main 
	optimization algorithm. 
	
	*constrTol* is the constraint violation tolerance for stopping 
	the algorithm. 
	
	*angleTol* is the gradient angle tolerance in degrees for 
	stopping the algorithm. 
	
	*stepScaling* is the divider of the lo-hi range for computing 
	the problem scaling. 
	
	*perturbationScaling* is the divider for the lo-hi range for 
	computing the perturbation used in sensitivity computation. 
	The lo-hi range for statistical parameters is equal to 
	2x *sigmaBox*. 
	
	*maximalStopperStep* is the maximal step for which the main 
	optimization stopper is invoked to check the alignment of 
	gradients. 
	
	*evaluatorOptions* specifies the option overrides for the 
	circuit evaluator. 
	
	*sensOptions* specifies the option overrides for the 
	sensitivity analysis. 
	
	*screenOptions* specifies the option overrides for the 
	screening. 
	
	*opOptimizerOptions* specifies the option overrides for the 
	optimizer used in the space of operating parameters. 
	
	*optimizerOptions* specifies the option overrides for the 
	main optimizer. 
	
	
	This is a callable object with an optional argument specifying 
	which worst cases to compute. If given, the argument must be a 
	list of entries. Every entry is either 
	
	* a tuple of the form (``name``,``type``), where ``name`` is 
	  the measure name and ``type`` is ``lower`` or ``upper``
	* a string specifying the measure name. In this case the type 
	  of comuted worst case is given by the presence of the 
	  ``lower`` and the ``upper`` entries in the measure's 
	  description. 
	  
	If no argument is specified, all worst cases corresponding to 
	lower/upper bounds of all *measures* are computed. These bounds 
	are specified as the ``lower`` and the ``upper`` member of the 
	measurement description dictionary. 
	
	The results are stored in the :attr:`results` member. They are 
	represented as a list of dictionaries with the following members:
	
	* ``name`` - name of the performance measure
	* ``component`` - index of the performance measure's component
	  ``None`` for scalar performance measures
	* ``beta`` - targeted distance of statistical parameters
	* ``type`` - ``lower`` or ``upper``
	* ``passes`` - number of algorithm passes
	* ``evals`` - number of evaluations
	* ``status`` - ``OK`` or ``FAILED``
	* ``nominal`` - nominal performance
	* ``nominal_wcop`` - performance at nominal statistical 
	  parameters and initial worst case operating parameters
	* ``linwc`` - performance at the linearized worst case point
	* ``wc`` - worst case performance (at the worst case point)
	* ``dist`` - distance of worst case point from the origin of
	  the statistical parameters
	* ``op`` - operating parameter values at the worst case point
	* ``stat`` - statistical parameter values at the worst case point 
	* ``modules`` - input file modules from the corner where the measure 
	  was evaluated
	* ``head`` - name of the head used for evaluating this measure

	For a failed measure the performance value is ``np.nan``. 
	
	Status FAILED means that the algorithm failed to converge in 
	*maxPass* passes. 
	 
	Objects of this type store the number of analyses performed 
	during the last call to the object in a dictionary stored in 
	the :attr:`analysisCount` member. 
	
	The return value of a call to an object of this class is a 
	tuple holding the results structure and the *analysisCount* 
	dictionary. 
	"""
	def __init__(
		self, heads, analyses, measures, corners, 
		statParamDesc, opParamDesc, fixedParams={}, variables={}, debug=0, 
		beta=3.0, sigmaBox=None, linearWc=True, alternating=True, 
		maxPass=20, wcStepTol=0.01, stepTol=0.01, constrTol=0.01, angleTol=15, 
		stepScaling=4, perturbationScaling=64, maximalStopperStep=0.5, 
		evaluatorOptions={}, sensOptions={}, 
		screenOptions={ 
			'contribThreshold': 0.01, 
			'cumulativeThreshold': 0.25, 
			'useSens': False, 
			'squared': True, 
		}, 
		opOptimizerOptions={}, optimizerOptions={}, 
		spawnerLevel=1
	):
		self.heads=heads
		self.analyses=analyses
		self.measures=measures
		self.corners=corners
		self.statParamDesc=statParamDesc
		self.opParamDesc=opParamDesc
		self.debug=debug
		self.beta=beta
		if self.beta<=0:
			raise PyOpusError(DbgMsg("WC", ("Beta must be greater than zero.")))  
		if sigmaBox is None:
			# Sensible default
			self.sigmaBox=10 if beta<=5 else 2*beta
		else:
			self.sigmaBox=sigmaBox
		# Check sigmaBox
		if self.sigmaBox<2*self.beta:
			raise PyOpusError(DbgMsg("WC", ("Box constraint on statistical parameters must be greater than 2*beta.")))  
		self.linearWc=linearWc
		self.alternating=alternating
		self.evaluatorOptions=evaluatorOptions
		self.sensOptions=sensOptions
		self.screenOptions=screenOptions
		self.opOptimizerOptions=opOptimizerOptions
		self.optimizerOptions=optimizerOptions
		self.maxPass=maxPass
		self.wcStepTol=wcStepTol
		self.stepTol=stepTol
		self.constrTol=constrTol
		self.angleTol=angleTol
		self.stepScaling=stepScaling # 16
		self.perturbationScaling=perturbationScaling # 64 # 5 # 8 # 5
		self.maximalStopperStep=maximalStopperStep # 0.5 # 0.1 # 0.1
		self.variables=variables
		
		self.spawnerLevel=spawnerLevel
		
		self.vectorLengths={}
		self.measureCHD={}
		
		# Process fixed parameters
		self.fixedParams={}
		if fixedParams is not None and len(fixedParams)>0:
			if type(fixedParams) is list or type(fixedParams) is tuple:
				lst=fixedParams
			else:
				lst=[fixedParams]
			for entry in lst:
				nameList=list(entry.keys())
				if len(nameList)>0 and type(entry[nameList[0]]) is dict:
					# Extract init
					self.fixedParams.update(
						paramDict(
							listParamDesc(entry, nameList, 'init'), 
							nameList
						)
					)
				else:
					self.fixedParams.update(entry)
		
		# Parameter names and counts
		self.opNames=list(self.opParamDesc.keys())
		self.opNames.sort()
		self.nOp=len(self.opNames)
		self.statNames=list(self.statParamDesc.keys())
		self.statNames.sort()
		self.nStat=len(self.statNames)
		
		# Parameter ranges
		self.opLo=np.array(listParamDesc(self.opParamDesc, self.opNames, "lo"))
		self.opHi=np.array(listParamDesc(self.opParamDesc, self.opNames, "hi"))
		
		# Transform
		self.transform=ParameterTransformation(
			{name: desc['dist'] for name, desc in self.statParamDesc.items()}, 
			forwardMember="fromSND", inverseMember="toSND"
		)
		
		# Nominal values
		self.opNom=np.array(listParamDesc(self.opParamDesc, self.opNames, "init"))
	
	def jobGenerator(self, wcSpecs=None):
		# Prepare jobs
		if wcSpecs is None:
			wcSpecs=list(self.measures.keys())
		
		isList=False
		try:
			nbeta=len(self.beta)
			isList=True
		except:
			nbeta=1
		ii=0
		for jj in range(nbeta):
			if not isList:
				jj=None
			for wcSpec in wcSpecs:
				# wcSpec is a tuple
				if type(wcSpec) is tuple:
					wcName, wcType = wcSpec
					wcTypes=[wcType]
				else:
					wcName=wcSpec
					wcTypes=[]
					if 'lower' in self.measures[wcName]:
						wcTypes+=['lower']
					if 'upper' in self.measures[wcName]:
						wcTypes+=['upper']
				if (
					"vector" in self.measures[wcName] and self.measures[wcName]["vector"]
				):
					if (
						self.vectorLengths is None or 
						wcName not in self.vectorLengths
					):
						# Error
						raise PyOpusError(DbgMsg("WC", f"Number of components unknown for '{wcName}'."))
					components=range(self.vectorLengths[wcName])
				else:
					components=[None]
				
				for wcType in wcTypes:
					for component in components:
						yield (
							self.jobProcessor, 
							[
								ii, jj, wcName, 
								self.measureCHD[wcName], 
								component, wcType
							]
						)
						ii+=1
				
			if not isList:
				break
	
	def jobProcessor(self, index, betaIndex, wcName, chd, component, wcType):
		if betaIndex is None:
			beta=self.beta
		else:
			beta=self.beta[betaIndex]
		return self.compute(beta, wcName, chd, component, wcType=="lower")
		
	def jobCollector(self, results, analysisCount):
		# Collect results
		while True:
			index, job, retval = (yield)
			summary, anCount = retval
			updateAnalysisCount(analysisCount, anCount)
			if len(results)<=index:
				results.extend([None]*(index+1-len(results)))
			results[index]=summary
			if self.debug>1:
				DbgMsgOut("WC", self.formatResults(results, details=True))
	
	def __call__(self, wcSpecs=None):
		# Clean up results
		self.results=[]
		self.analysisCount={}
		
		# Initialize
		results=[]
		initialRes, analysisCount = self.initialEvaluation(wcSpecs)
		
		# Store results
		self.results=results
		self.analysisCount=analysisCount
		
		# If no operating nor statistical parameters are given
		# construct a result structure and return
		if self.nOp==0 and self.nStat==0:
			isList=False
			try:
				nbeta=len(self.beta)
				isList=True
			except:
				nbeta=1
			ii=0
			for jj in range(nbeta):
				if not isList:
					jj=None
				for wcSpec in wcSpecs:
					# wcSpec is a tuple
					if type(wcSpec) is tuple:
						wcName, wcType = wcSpec
						wcTypes=[wcType]
					else:
						wcName=wcSpec
						wcTypes=[]
						if 'lower' in self.measures[wcName]:
							wcTypes+=['lower']
						if 'upper' in self.measures[wcName]:
							wcTypes+=['upper']
					if (
						"vector" in self.measures[wcName] and self.measures[wcName]["vector"]
					):
						if (
							self.vectorLengths is None or 
							wcName not in self.vectorLengths
						):
							# Error
							raise PyOpusError(DbgMsg("WC", f"Number of components unknown for '{wcName}'."))
						components=range(self.vectorLengths[wcName])
					else:
						components=[None]
					
					for wcType in wcTypes:
						for component in components:
							wcValue = next(iter(initialRes[wcName].values()))
							if wcValue is None:
								wcValue = np.nan
							else:
								if component is not None:
									wcValue=wcValue[component]
							cornerName, headName, cornerDef = self.measureCHD[wcName]
							entry = {
								"name": wcName, 
								"component": component, 
								"beta": self.beta if jj is None else self.beta[jj], 
								"type": wcType, 
								"passes": 0, 
								"evals": 1, 
								"status": "OK" if wcValue is not None else "FAILED", 
								"nominal": wcValue, 
								"nominal_wcop": wcValue, 
								"wc": wcValue, 
								"dist": 0, 
								"op": {}, 
								"stat": {}, 
								"modules": cornerDef["modules"], 
								"head": headName, 
							}

							if self.linearWc:
								entry["linwc"] = wcValue
							
							results.append(entry)
			
			# Initial evaluation only, return constructed WC results
			return results, analysisCount

		cOS.dispatch(
			jobList=self.jobGenerator(wcSpecs), 
			collector=self.jobCollector(results, analysisCount), 
			remote=self.spawnerLevel<=1
		)
		
		if self.debug>1:
			DbgMsgOut("WC", f"Analysis count: {analysisCount}")
			DbgMsgOut("WC", "Results:")
			DbgMsgOut("WC", self.formatResults(details=True))
		
		return self.results, self.analysisCount
	
	# Initial evaluation, get corners, determine vector lengths, get nominal performance
	def initialEvaluation(self, wcSpecs):
		# List of specs
		if wcSpecs is None:
			wcNames=list(self.measures.keys())
		else:
			wcNames=set()
			for spec in wcSpecs:
				if type(spec) is tuple:
					wcNames.add(spec[0])
				else:
					wcNames.add(spec)
			wcNames=list(wcNames)
		
		# Evaluator
		ev=PerformanceEvaluator(
			self.heads, self.analyses, self.measures, self.corners, variables=self.variables, 
			activeMeasures=wcNames, 
			paramTransform=self.transform, 
			spawnerLevel=self.spawnerLevel-1, **self.evaluatorOptions
		)
		
		# Parameters
		param={ name: desc['init'] for name, desc in self.opParamDesc.items() }
		param.update({ name: 0.0 for name in self.statNames })
		
		# Evaluate
		res, anCount = ev([param, self.fixedParams])
		
		# Extract vector lengths
		for name in wcNames:
			# Value
			val=next(iter(res[name].values()))
			cornerName=next(iter(res[name].keys()))
			# Check value
			if val is None:
				raise PyOpusError(DbgMsg("WC", f"Evaluation of '{name}' at initial point failed."))
			# Vector length
			if 'vector' in self.measures[name] and self.measures[name]['vector']:
				self.vectorLengths[name]=val.shape[0]
			# Corner
			headName, corner = next(iter(ev.cornersCH[cornerName].items()))
			self.measureCHD[name]=cornerName, headName, corner
		
		return res, anCount
	
	# Worst case across op parameters
	def opWorstCase(self, ev, wcName, component, startStep=1.0, atStatx=None, lower=True):
		# Reset analysis counter
		analysisCount={}
		
		# Initial point for operating parameters
		fixedParams={}
		
		# Prepare list of fixed parameters
		fixedParams.update(self.fixedParams)
		
		# Add statistical parameters if given
		if atStatx is not None:
			fixedParams.update(
				paramDict(atStatx, self.statNames)
			)
		else:
			# Set statistical parameters to 0 if not given
			fixedParams.update(
				paramDict(np.zeros(self.nStat), self.statNames)
			)
		
		# Prepare function
		ev.setParameters(fixedParams)

		fun=Aggregator(
			ev, [{
				'measure': wcName, 
				'norm': Nabove(0.0, 1.0, 1e6) if lower else Nbelow(0.0, 1.0, 1e6), 
				'shape': Slinear2(-1.0,-1.0), 
				'reduce': Rworst(component)
			}], self.opNames
		)
			
		# No op starting point, do corners first
		
		# Evaluate extremes
		if self.debug:
			DbgMsgOut("WC", f"  Evaluating extreme op variations and nominal point, {dbgName(wcName, component)}, {'lower' if lower else 'upper'}")
			
		pset=np.zeros((2*self.nOp+1,self.nOp))
		nameset=["nominal"]
		for ii in range(self.nOp):
			# Positive variation
			pset[1+2*ii][:]=self.opNom
			pset[1+2*ii][ii]=self.opHi[ii]
			nameset.append(self.opNames[ii]+" hi")
			# Negative variation
			pset[2+2*ii][:]=self.opNom
			pset[2+2*ii][ii]=self.opLo[ii]
			nameset.append(self.opNames[ii]+" lo")
			
		# Add nominal
		pset[0][:]=self.opNom
			
		# Evaluate (TODO: do this in parallel)
		history=np.zeros(pset.shape[0])
		for ii in range(pset.shape[0]):
			res, anCount = ev(paramDict(pset[ii][:], self.opNames))
			updateAnalysisCount(analysisCount, anCount)
			
			# history[ii]=res[wcName]['default']
			hval=next(iter(res[wcName].values()))
			if hval is None:
				history[ii]=np.nan
			else:
				if component is not None:
					hval=hval[component]
				history[ii]=hval
			
			if self.debug>1:
				DbgMsgOut("WC", f"{ii+1} {nameset[ii]}: {dbgName(wcName, component)}={NA(history[ii]):e}")
		
		nevals=pset.shape[0]
		
		# Extract nominal 
		nomPerf=history[0]
		result={'nominal': nomPerf}
		
		# Are there any op parameters
		if self.nOp==0:
			# No op parameters, stop
			if self.debug:
				DbgMsgOut("WC", "  No op parameters.")
			
			result['nominal_wcop']=nomPerf
			# result, worst op param values, analyses count, number of evals
			return result, np.array([]), analysisCount, nevals
		
		# Extract norm
		nmax=np.array(history).max()
		nmin=np.array(history).min()
		norm=nmax-nmin
		
		if norm==0.0:
			norm=1.0
		# print("norm", norm)
		
		# Construct worst corner (starting point for op param optimization)
		if self.debug:
			DbgMsgOut("WC", f"  Constructing worst op parameters, {dbgName(wcName, component)}")
			
		worstOpx=self.opNom.copy()
		for ii in range(self.nOp):
			pos=history[1+2*ii]
			neg=history[2+2*ii]
			if lower:
				if pos<nomPerf and pos<neg:
					worstOpx[ii]=self.opHi[ii]
					if self.debug:
						DbgMsgOut("WC", f"    {self.opNames[ii]} hi")
				elif neg<nomPerf and neg<pos:
					worstOpx[ii]=self.opLo[ii]
					if self.debug:
						DbgMsgOut("WC", f"    {self.opNames[ii]} lo")
			else:
				if pos>nomPerf and pos>neg:
					worstOpx[ii]=self.opHi[ii]
					if self.debug:
						DbgMsgOut("WC", f"    {self.opNames[ii]} hi")
				elif neg>nomPerf and neg>pos:
					worstOpx[ii]=self.opLo[ii]
					if self.debug:
						DbgMsgOut("WC", f"    {self.opNames[ii]} lo")
		
		# print "initial", worstOpx
		
		# Confirm by optimization
		if self.debug:
			DbgMsgOut("WC", f"  Confirming worst op parameters, {dbgName(wcName, component)}")
			
		# Prepare function
		ev.setParameters(fixedParams)
		fun=Aggregator(
			ev, [{
				'measure': wcName, 
				# Because we use Slinear2(-1,-1) we must penalize failures with -1e6
				'norm': Nabove(nomPerf, norm, -1e6) if lower else Nbelow(nomPerf, norm, -1e6), 
				'shape': Slinear2(-1.0,-1.0), 
				'reduce': Rworst(component)
			}], self.opNames
		)
		
		optimizerDefaults={
			# 'stepBase': 2, 'meshBase': 16, 'initialMeshDensity': 8.0,
			## 'stepBase': 2, 'meshBase': 4, 'initialMeshDensity': 32, 
			## 'maxStep': 1, 'stopStep': 0.1,
			'startStep': startStep, 
			'stepBase': 4, 'meshBase': 16, 'initialMeshDensity': 2.0**20, # 16384, 
			'maxStep': 1.0, 'stopStep': self.wcStepTol, 
			'protoset': 2, # minimal=0, maximal=1, 2=orthogonal n+1
			'unifmat': 5, # 5=nxn Sobol
			'generator': 2, # UniMADS
			'rounding': 0, 'modelOrdering': True, 
			'roundOnFinestMeshEntry': True, 
			'speculativePollSearch': True, 'speculativeModelSearch': False, 
			'model': True, 
			'HinitialDiag': 0.0, 
			'boundSnap': True, 'boundSlide': True, 
			'qpFeasibilityRestoration': False, 
			'stepCutAffectsUpdate': True, 'speculativeStepAffectsUpdate': True, 
			'rho':16, 'rhoNeg': 1.0, 
			'linearUpdate': True, 'simplicalUpdate': True, 
			'boundStepMirroring': False, 
			'linearUpdateExtend': False, 
			'maxiter': None, # 'hmax': 100.0, 
			'cache': True, 
			# 'sufficientDescent': sd
		}
		optimizerDefaults.update(self.opOptimizerOptions)
		opt=optimizerClass("QPMADS")(
			fun, self.opLo, self.opHi, 
			scaling=(self.opHi-self.opLo)/self.stepScaling, debug=0,  # 4
			**optimizerDefaults
		)
		collector=evalCollector(ev, wcName, component)
		if self.debug>1:
			opt.installPlugin(optReporter(0, ev, wcName, component, lower))
		opt.installPlugin(collector)
		opt.reset(worstOpx)
		opt.run()
		nevals+=opt.niter
		updateAnalysisCount(analysisCount, ev.analysisCount, opt.niter)
		
		# Extract performance at worst op parameters
		result['nominal_wcop']=collector.history[opt.bestIter-1]
		
		return result, opt.x, analysisCount, nevals
	
	# Sensitivity computation
	def sensitivityAndScreening(self, ev, atStatx, atOpx, wcName, component, lower, skipOp=False):
		ev.setParameters({})
		
		sensNames=self.statNames
		if not skipOp:
			sensNames=sensNames+self.opNames
		
		absPerturb={ 
			name: 2*self.sigmaBox/self.perturbationScaling 
			for name, desc in self.statParamDesc.items()
		}
		if not skipOp:
			absPerturb.update({
				name: (desc['hi']-desc['lo'])/self.perturbationScaling 
				for name, desc in self.opParamDesc.items()
			})
		
		sensDefaults={
			"diffType": "central", 
			'absPerturb': absPerturb, 
			"clipping": True, 
		}
		sensDefaults.update(self.sensOptions)
		
		# Set init to atOpx and atStatx
		opParamDesc={
			name: {
				'lo': self.opParamDesc[name]['lo'], 
				'hi': self.opParamDesc[name]['hi']
			} for name in self.opNames
		}
		statParamDesc={
			name: {
				'lo': -self.sigmaBox, 
				'hi': self.sigmaBox
			} for name in self.statNames
		}
		
		params={ self.statNames[ii]: atStatx[ii] for ii in range(atStatx.shape[0]) }
		if not skipOp:
			ev.setParameters(self.fixedParams)
			sens=Sensitivity(
				ev, [statParamDesc, opParamDesc], sensNames, 
				**sensDefaults
			)
			params.update({
				self.opNames[ii]: atOpx[ii] for ii in range(atOpx.shape[0])
			})
			propDiff,delta,anCount=sens(params)
		else:
			ev.setParameters([self.fixedParams, paramDict(atOpx, self.opNames)])
			sens=Sensitivity(
				ev, [statParamDesc], sensNames, 
				**sensDefaults
			)
			propDiff,delta,anCount=sens(params)
			
		if self.debug:
			DbgMsgOut("WC", f"  Screening, {dbgName(wcName, component)}")
		
		screenDefaults={
			'debug': self.debug, 
		}
		screenDefaults.update(self.screenOptions)
		
		# Get property differences for (measure, component)
		propDiff=sens.diffVector(wcName, next(iter(propDiff[wcName].keys())))
		if component is not None:
			# propDiff=propDiff[wcName]['default'][:,component]
			propDiff=propDiff[:,component]
		
		# Screening
		outNdx, inNdx = screen(propDiff, delta, sensNames, **screenDefaults)
		
		inNdxStat=list(set(inNdx).intersection(range(self.nStat)))
		inNdxStat.sort()
		inNdxOp=list(np.array(list(set(inNdx).intersection(range(self.nStat,self.nStat+self.nOp))))-self.nStat)
		inNdxOp.sort()
		
		outNdxStat=list(set(outNdx).intersection(range(self.nStat)))
		outNdxStat.sort()
		outNdxOp=list(np.array(list(set(outNdx).intersection(range(self.nStat,self.nStat+self.nOp))))-self.nStat)
		outNdxOp.sort()
		
		if self.debug>1:
			DbgMsgOut("WC", f"  Keeping {len(inNdx)} parameters")
			for ii in inNdx:
				DbgMsgOut("WC", "    "+sensNames[ii])
		
		return propDiff, delta, sens.analysisCount, sens.neval, inNdxStat, inNdxOp
	
	def wcOptimization(self, atStatx, atOpx, lastStep, inNdxStat, inNdxOp, outNdxStat, outNdxOp, ev, beta, beta0, nomPerf, norm, wcName, component, lower=True):
		# Prepare fixed parameters
		fixedParams={}
		# Copy fixed parameters
		fixedParams.update(self.fixedParams)
		# Screened out statistical parameters initial point
		fixedParams.update(
			paramDict(atStatx, self.statNames, outNdxStat)
		)
		# Screened out op parameters initial point
		fixedParams.update(
			paramDict(atOpx, self.opNames, outNdxOp)
		)
		
		# Prepare optimization parameter names, bounds
		screenedStatNames=[]
		screenedOpNames=[]
		nScrStat=len(inNdxStat)
		for ii in inNdxStat:
			screenedStatNames.append(self.statNames[ii])
		for ii in inNdxOp:
			screenedOpNames.append(self.opNames[ii])
		paramNames=screenedStatNames+screenedOpNames
		
		# Prepare bounds
		paramLo=np.hstack((-np.ones(len(inNdxStat))*self.sigmaBox, self.opLo[inNdxOp]))
		paramHi=np.hstack(( np.ones(len(inNdxStat))*self.sigmaBox, self.opHi[inNdxOp]))
		
		# Join worst statistical and worst op parameters as initial point
		paramIni=np.hstack((
			atStatx[inNdxStat], atOpx[inNdxOp]
		))
		
		# Param scaling for op parameters
		scale=(paramHi-paramLo)/self.stepScaling
		
		# Function
		ev.setParameters(fixedParams)
		fun=Aggregator(
			ev, [{
				'measure': wcName, 
				'norm': Nabove(nomPerf, norm, 1e6) if lower else Nbelow(nomPerf, norm, 1e6), 
				'shape': Slinear2(-1.0,-1.0), 
				'reduce': Rworst(component)
			}], paramNames
		)
		
		# Constraint
		con=StatConstr(nScrStat, beta, beta0)
		
		# Constraint Jacobian
		cJ=StatConstrJac(nScrStat, beta, beta0)
		
		# Prepare optimizer
		optimizerDefaults={
			#'stepBase': 8.0, 'meshBase': 32.0, 'initialMeshDensity': 32.0, 
			#'maxStep': 1.0, 'stopStep': 0.01, 
			'startStep': lastStep, 
			'stepBase': 4.0, 'meshBase': 16.0, 'initialMeshDensity': 2.0**20, # 16384.0,
			'maxStep': 1.0, 'stopStep': self.stepTol,
			'protoset': 2, # minimal=0, maximal=1, 2=orthogonal n+1
			'unifmat': 5, # 5 = nxn Sobol
			'generator': 2, # UniMADS
			'rounding': 0, 'modelOrdering': True, 'lastDirectionOrdering': True, 
			'roundOnFinestMeshEntry': True, 
			'speculativePollSearch': True, 'speculativeModelSearch': False, 
			'model': True, 
			'HinitialDiag': 0.0, 
			'boundSnap': True, 'boundSlide': True, 
			'qpFeasibilityRestoration': False, 
			'stepCutAffectsUpdate': True, 'speculativeStepAffectsUpdate': True, 
			'rho':16, 'rhoNeg': 1.0, 
			'linearUpdate': True, 'simplicalUpdate': True, 
			'boundStepMirroring': False, 
			'linearUpdateExtend': False, 
			# 'debug': 2, 
			'maxiter': None, 'hmax': 100.0, 
			'cache': True, 
		}
		optimizerDefaults.update(self.optimizerOptions)
		
		opt=optimizerClass("QPMADS")(
			fun, paramLo, paramHi, 
			constraints=con, clo=np.array([-np.inf]), chi=np.array([0.0]), cJ=cJ, scaling=scale, 
			**optimizerDefaults
		)
		collector=evalCollector(ev, wcName, component)
		
		# Install plugins
		if self.debug>1:
			opt.installPlugin(optReporter(nScrStat, ev, wcName, component, lower, beta0))
		opt.installPlugin(collector)
		
		stopper=wcStopper(
			constrTol=self.constrTol, angleTol=self.angleTol, maxStep=self.maximalStopperStep, 
			name=wcName, component=component, n=nScrStat, beta=beta, beta0=beta0, debug=self.debug
		)
		opt.installPlugin(stopper)
		
		opt.reset(paramIni)
		opt.run()
		
		# Use stopper's iteration
		if stopper is not None and stopper.it is not None:
			it=stopper.it
			x=stopper.x
		else:
			it=opt.bestIter
			x=opt.x
			
		# Extract statistical parameters
		solStat=paramDict(x[:nScrStat], screenedStatNames)
		solStat.update(paramDict(atStatx, self.statNames, outNdxStat))
		atStatx=np.array(paramList(solStat, self.statNames))
		
		# Extract operating parameters
		solOp=paramDict(x[nScrStat:], screenedOpNames)
		solOp.update(paramDict(atOpx, self.opNames, outNdxOp))
		atOpx=np.array(paramList(solOp, self.opNames))
		
		# Extract worst case 
		worstPerf=collector.history[it-1]
		linPerf=collector.history[0]
		analysisCount={}
		nevals=opt.niter
		updateAnalysisCount(analysisCount, ev.analysisCount, opt.niter)
		
		# Transform to actual parameter values for storage
		result={
			'wc': worstPerf, 
			'stat': self.transform(solStat), 
			'op': solOp, 
			'dist': (atStatx**2).sum()**0.5, 
		}
		if self.linearWc:
			result['linwc']=linPerf
		
		return result, atStatx, atOpx, opt.step, analysisCount, nevals
	
	def compute(self, beta, wcName, chd, component=None, lower=True):
		# Reset analysis counter
		analysisCount={}
		
		# Extract CHD
		cornerName, headName, cornerDef = chd
		
		# Blank result structure
		result={
			'name': wcName, 
			'component': component, 
			'beta': beta, 
			'type': 'lower' if lower else 'upper', 
			'passes': 0, 
			'evals': 0, 
			'status': None, 
			'nominal': None, 
			'nominal_wcop': None, 
			'linwc': None, 
			'wc': None, 
			'op': None, 
			'stat': None, 
			'modules': cornerDef['modules'], 
			'head': headName, 
			'dist': None
		}
		
		if self.debug:
			DbgMsgOut("WC", f"Running {dbgName(wcName, component)}, {result['type']} at beta={NA(beta):e}")
			
		# Construct evaluator
		ev=PerformanceEvaluator(
			self.heads, self.analyses, self.measures, self.corners, variables=self.variables, 
			activeMeasures=[wcName], 
			paramTransform=self.transform, 
			spawnerLevel=self.spawnerLevel-1, **self.evaluatorOptions
		)
		
		# Check corner count
		for headName, corners in ev.cornersHC.items():
			if len(corners)>1:
				raise PyOpusError(DbgMsg("WC", f"More than one corner specified for head '{headName}'."))
			
		# Initial statistical parameters
		atStatx=np.zeros(self.nStat)
		
		# Evaluations counter
		nevals=[]
		
		# Worst op parameters
		result1, atOpx, anCount, nev = self.opWorstCase(ev, wcName, component, lower=lower)
		updateAnalysisCount(analysisCount, anCount)
		nevals.append(nev)
		result.update(result1)
		
		# Initial worst performance
		atWorstCase=result['nominal_wcop']
		# print("initial", atWorstCase, atOpx)

		# Performance evaluation failed at worst op parameters, stop
		if atWorstCase is None:
			if self.debug:
				DbgMsgOut("WC", f"  Evaluation failed at worst op parameters, stopping ({dbgName(wcName, component)})")
			result['status']="FAILED"
			result['passes']=0
			result['evals']=np.array(nevals).sum()
			return result, analysisCount

		atPass=0
		inNdxStat=[]
		inNdxOp=[]
		lastStep=0.25
		while True:
			# Assume op parameters did not change
			opChanged=False
			
			# Performance evaluation failed in previous pass, stop
			if atWorstCase is None:
				if self.debug:
					DbgMsgOut("WC", f"  Evaluation failed in previous pass, stopping ({dbgName(wcName, component)})")
				result['status']="FAILED"
				break

			# Confirm op parameters
			if self.alternating and atPass>0:
				# print("before", atWorstCase, atOpx)
			
				# Start with small step
				#result1, newAtOpx, anCount, nev = cOS.dispatchSingle(
				#	self.opWorstCase, 
				#	args=[ev, wcName], 
				#	kwargs={'startStep': 1.0/4**2, 'atStatx': atStatx, 'lower': lower}, 
				#	remote=self.spawnerLevel<=2
				#)
				result1, newAtOpx, anCount, nev = self.opWorstCase(
					ev, wcName, component, startStep=1.0/4**2, atStatx=atStatx, lower=lower
				)
				updateAnalysisCount(analysisCount, anCount)
				nevals.append(nev)
				# print("after", atWorstCase, atOpx)
				
				# Get new worst case
				# If evaluation failed at new op parameters, keep the old ones
				newWorstCase=result1['nominal_wcop']
				if (
						newWorstCase is not None and
						((lower and newWorstCase<atWorstCase) or (not lower and newWorstCase>atWorstCase)) and
						(np.abs(newWorstCase-atWorstCase)/np.abs(result['nominal']-atWorstCase)>=self.constrTol)
				): 
					opChanged=True
					atOpx=newAtOpx
					atWorstCase=newWorstCase
				
				if self.debug:
					# print(atOpx)
					# print(newAtOpx)
					if opChanged:
						DbgMsgOut("WC", "  OP parameters changed")
					else:
						DbgMsgOut("WC", "  OP parameters unchanged")
			
			# Do we have stat parameters
			if self.nStat==0:
				# No stat parameters, stop
				if self.debug:
					DbgMsgOut("WC", "  No stat parameters.")
			
				atPass+=1
				result['status']="OK"
				result['stat']=np.array([])
				result['op']=paramDict(atOpx, self.opNames)
				result['wc']=result['nominal_wcop']
				break
				
			# Sensitivity and screening
			if self.debug:
				DbgMsgOut("WC", f"  Computing sensitivity, {dbgName(wcName, component)}, pass {atPass+1}")
				
			# Skip op sensitivity when alternating
			# No need to spawn this one, it spawns its own subtasks
			propDiff, delta, anCount, nev, inStat, inOp = self.sensitivityAndScreening(ev, atStatx, atOpx, wcName, component, lower, skipOp=self.alternating)
			updateAnalysisCount(analysisCount, anCount)
			nevals.append(nev)
			screenChanged=not (set(inStat).issubset(set(inNdxStat)) and set(inOp).issubset(set(inNdxOp)))
			
			# No parameters left after screening in first pass, stop
			if len(inStat)+len(inOp)==0 and atPass==0:
				# No stat parameters, stop
				if self.debug:
					DbgMsgOut("WC", "  No parameters left after initial screening, stopping.")
			
				atPass+=1
				result['status']="OK"
				result['stat']=self.transform(
					paramDict(np.zeros(self.nStat), self.statNames)
				)
				result['op']=paramDict(atOpx, self.opNames)
				result['wc']=result['nominal_wcop']
				result['dist']=0.0
				break
			
			# Is the set of screened parameters unchanged
			if not screenChanged and not opChanged:
				if self.debug:
					DbgMsgOut("WC", "  Stopping")
				result['status']="OK"
				break
						
			# New parameters set - accumulate
			newNdxStat=set(inNdxStat).union(inStat)
			newNdxOp=set(inNdxOp).union(inOp)
			
			# Report
			if self.debug>1:
				DbgMsgOut("WC", f"  Parameter set ({len(newNdxStat)+len(newNdxOp)})")
				for ii in newNdxStat:
					flag=" "
					if ii in inStat and ii not in inNdxStat:
						flag="*"
					DbgMsgOut("WC", "    "+flag+self.statNames[ii])
				for ii in newNdxOp:
					flag=" "
					if ii in inOp and ii not in inNdxOp:
						flag="*"
					DbgMsgOut("WC", "    "+flag+self.opNames[ii])
				
			# Update
			inNdxStat=newNdxStat
			inNdxOp=newNdxOp
			
			# Complement
			outNdxStat=list(set(range(self.nStat)).difference(inNdxStat))
			outNdxOp=list(set(range(self.nOp)).difference(inNdxOp))
			
			# Make it a list and sort it
			inNdxStat=list(inNdxStat)
			inNdxOp=list(inNdxOp)
			inNdxStat.sort()
			inNdxOp.sort()
			
			# Compute the norm of the performance measure 
			# If some finite difference computation failed in sensitivityAndScreening()
			# the corresponding component of propDiff is nan. Replace all nans with 0, 
			# i.e. assume 0 sensitivity. 
			propDiff[np.isnan(propDiff)] = 0
			norm=np.abs(beta*((propDiff/delta)[:self.nStat]**2).sum()**0.5)
			if norm==0.0:
				norm=1.0
			
			# Compute linear worst case for statistical parameters, use it as initial point in first pass
			if atPass==0 and self.linearWc and len(inNdxStat)>0:
			# if self.linearWc and len(inNdxStat)>0: 
				# Sensitivities to statistical parameters
				sens=(propDiff/delta)
				ssens=sens[:self.nStat]
				# beta0
				# beta0=(np.array(atStatx)[outNdxStat]**2).sum()**0.5
				
				# Consider only screened parameters
				ssens[outNdxStat]=0.0
				
				# Compute linear worst case of statistical parameters
				# Multiply by 1-1e-7 to make sure initial point is feasible
				# atStatxLin=(1.0-1e-7)*((beta**2-beta0**2)**0.5)*ssens/(ssens**2).sum()**0.5
				ssensNorm=(ssens**2).sum()**0.5
				if ssensNorm!=0.0:
					atStatxLin=(1.0-1e-7)*beta*ssens/ssensNorm
				else:
					atStatxLin=np.zeros(self.nStat)
				if lower:
					atStatxLin=-atStatxLin
				# atStatx[inNdxStat]=atStatxLin[inNdxStat]
				atStatx=atStatxLin
				
			# Compute beta0 corresponding to screened out statistical parameters
			beta0=(np.array(atStatx)[outNdxStat]**2).sum()**0.5
			
			# Main optimization
			if self.debug:
				DbgMsgOut("WC", f"  Optimization, {dbgName(wcName, component)}, pass {atPass+1}")
			
			#result1, atStatx, atOpx, lastStep, anCount, nev = cOS.dispatchSingle(
			#	self.wcOptimization, 
			#	args=[atStatx, atOpx, lastStep*4, inNdxStat, inNdxOp, outNdxStat, outNdxOp, ev, beta, beta0, result['nominal'], norm, wcName, lower], 
			#	remote=self.spawnerLevel<=2
			#)
			result1, atStatx, atOpx, lastStep, anCount, nev = self.wcOptimization(
				atStatx, atOpx, lastStep*4, inNdxStat, inNdxOp, outNdxStat, outNdxOp, ev, beta, beta0, result['nominal'], norm, wcName, component, lower
			)
			updateAnalysisCount(analysisCount, anCount)
			nevals.append(nev)
			
			# Get new worst case
			atWorstCase=result1['wc']
			
			# Ignore linear wc result for all but the first pass
			if atPass>0 or not self.linearWc:
				del result1['linwc']
			result.update(result1)
		
			# Increase pass count
			atPass+=1
			
			if self.maxPass is not None and atPass>=self.maxPass:
				if self.debug:
					DbgMsgOut("WC", f"  Maximum number of passes reached, stopping ({dbgName(wcName, component)})")
				result['status']="FAILED"
				break
			
			# print(wcName, atPass, ":", nevals, " ..", np.array(nevals).sum())
			
		result['passes']=atPass
		result['evals']=np.array(nevals).sum()
		# print(nevals)
		
		# pprint(result['stat'])
		# pprint(result['op'])
		
		return result, analysisCount
	
	def formatResults(self, results=None, nMeasureName=10, nResult=15, nPrec=5, nEvalPrec=4, details=False):
		"""
		Formats the results as a string. 
		
		*results* is the results structure. If not given the 
		:attr:`results` member is used. 
		
		*nMeasureName* specifies the formatting width for the 
		performance measure name. 
		
		*nResult* and *nPrec* specify the formatting width and the 
		number of significant digits for the performance measure 
		values. 
		
		*nEvalPrec* is the number of spaces reserved for the 
		evaluations count. 
		
		If *details* is ``True`` the nominal performance and the 
		performace at the linear worst case are also formatted. 
		"""
		if results is None:
			results=self.results
		txt=""
		first=True
		for res in results:
			if res is None:
				continue
			if not first:
				txt+="\n"
			else:
				first=False
			measure=self.measures[res['name']]
			txt += f"{dbgName(res['name'], res['component']):>{nMeasureName}s}"
			txt+=" < " if res['type']=='upper' else " > "
			txt+=fmtF(res["wc"], nResult, nPrec)
			if res['type'] in measure:
				# Failed worst case (wc is None) is reported as a violation
				if res['wc'] is not None and (
					(res['type']=='lower' and res['wc']>=measure['lower']) or
					(res['type']=='upper' and res['wc']<=measure['upper'])
				):
					txt+="   "
				else:
					txt+=" o "
				txt += f"goal={fmtF(measure[res['type']])}"
			else:
				txt += f" ? goal={fmtF(None)}"
			if details:
				txt+=" nom="+fmtF(res["nominal"], nResult, nPrec)
				txt+=" lin="+fmtF(res["linwc"], nResult, nPrec)
			txt+=" d="+fmtF(res["dist"], nResult, nPrec)
			txt += f" neval={res['evals']:>{nEvalPrec}d}"
			txt += f" {res['passes']}"
			txt+=" "+res['status']
		
		return txt
