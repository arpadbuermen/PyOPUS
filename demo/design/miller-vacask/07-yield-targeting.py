# Yield targeting

from definitions import *
from pyopus.design.yt import YieldTargeting
from pyopus.evaluator.aggregate import formatParameters
# If MPI is imported an application not using MPI will behave correctly
# (i.e. only slot 0 will run the program) even when started with mpirun/mpiexec
from pyopus.parallel.mpi import MPI
from pyopus.parallel.cooperative import cOS


if __name__=='__main__':
	atDesign={
		# Result of design across corners
		  'c_out':   8.9927771078152417e-13,
		 'diff_l':   5.5010127459253703e-07,
		 'diff_w':   5.3904971215621194e-06,
		 'load_l':   4.5632010212870358e-07,
		 'load_w':   1.2903462611747256e-05,
		 'mirr_l':   1.0780160698495493e-06,
		'mirr_ld':   6.7678926089552582e-07,
		 'mirr_w':   3.5964595324068664e-05,
		'mirr_wd':   3.9105057741823637e-06,
		'mirr_wo':   1.2231772290762777e-05,
		  'out_l':   4.3744273095898316e-07,
		  'out_w':   9.4938237518467491e-06,
		  'r_out':   4.9902298597233967e+03,
	}
	
	# Create corner with the Monte Carlo model
	corners={
		'mc': {
			'params': {},
			'modules': [ 'mc' ]
		}
	}

	# Fixed nominal corner (Monte Carlo model, nominal op and statistical parameters)
	# Measures whose worst case satisfies the requirements are evaluated here
	# during sizing (see fixedCornersForNoWorstCase below).
	fixedCorners={
		('nom', ('vacask',)): {
			'params': {
				**{ name: 0.0 for name in statParams.keys() },
				**{ name: desc['init'] for name, desc in opParams.items() }
			},
			'modules': [ 'mc' ]
		}
	}

	# Remove transient analysis measures, design with DC and AC measures only
	#for name in ['tsetup', 'tsetdn', 'slewup', 'slewdn', 'overshup', 'overshdn' ]:
	#	del measures[name]
		
	# Worst case performances (skip area, phase_slope)
	wcList=list(measures.keys())
	wcList.sort()
	wcList.remove('area')
	wcList.remove('ph_slope')
	
	# Prepare parallel environment
	cOS.setVM(MPI(mirrorMap={'*':'.'}))
	
	# CBD settings
	initialCbdOptions={ 
		'debug': 1, 'method': 'global', 'stepTol': 1e-5, 
		'norms': { 'area': 100e-12, 'vgs_drv': 1e-3, 'vds_drv':1e-3 }, 
		'failurePenalty': 1e6, 
		'tradeoffs': 1e-6, 
		'stopWhenAllSatisfied': True, 
	}
	
	# CBD settings for second and later passes
	cbdOptions={}
	cbdOptions.update(initialCbdOptions)
	# cbdOptions['method']='local'
	
	wcOptions={
		'stepTol': 0.01, 
		'debug': 0, 
	}
	
	# 3-sigma target yield
	yt=YieldTargeting(
		designParams, statParams, opParams, 
		heads, analyses, measures, corners, variables=variables,
		# Evaluate measures without worst-case corners in the nominal corner
		fixedCorners=fixedCorners, fixedCornersForNoWorstCase=True,
		beta=3.0, wcSpecs=wcList,
		# Comment out start with initial point (lo+hi)/2 and perform initial nominal design
		initial=atDesign, initialNominalDesign=False, 
		# Initial nominal optimization
		initialCbdOptions=initialCbdOptions, 
		# First pass optiomation
		firstPassCbdOptions=initialCbdOptions, 
		# Main optimization
		cbdOptions=cbdOptions, 
		# Worst-case analysis
		wcOptions=wcOptions, 
		debug=2, spawnerLevel=1
	)
	atDesign, agg, wc, anCount = yt()
	print(formatParameters(atDesign))
	print(wc.formatResults())
	if agg is not None:
		print(agg.formatResults())
	print(anCount)
	
	# Finalize cOS parallel environment
	cOS.finalize()
	
# Result 
#           c_out:   9.5537235290798509e-13
#          diff_l:   1.0658148158983008e-06
#          diff_w:   6.5013057901064406e-06
#          load_l:   1.8508141777987862e-06
#          load_w:   1.7279146059387616e-05
#          mirr_l:   1.4093974490004466e-06
#         mirr_ld:   7.3743199883038955e-07
#          mirr_w:   2.2719257009593370e-05
#         mirr_wd:   1.6958385464233149e-06
#         mirr_wo:   1.7156644921472576e-05
#           out_l:   2.6680173515769919e-07
#           out_w:   1.1692244166193500e-05
#           r_out:   1.1678997023822742e+01
# 
#       cmrr >     6.88176e+01   goal=   6.00000e+01 d=    2.99453e+00 neval= 448 2 OK
#       gain >     6.69772e+01   goal=   6.00000e+01 d=    3.00000e+00 neval= 167 2 OK
#       isup <     1.91056e-04   goal=   1.00000e-03 d=    3.00000e+00 neval= 178 2 OK
#     out_op >    -1.23822e-02   goal=  -1.25000e-02 d=    3.00000e+00 neval= 129 1 OK
#     out_op <     1.22155e-02   goal=   1.25000e-02 d=    3.00000e+00 neval= 116 1 OK
#   overshdn <     7.27781e-02   goal=   1.50000e-01 d=    2.99850e+00 neval= 394 1 OK
#   overshup <     1.23226e-01   goal=   1.50000e-01 d=    2.99819e+00 neval= 305 2 OK
#         pm >     6.25194e+01   goal=   5.00000e+01 d=    3.01904e+00 neval= 150 1 OK
#   psrr_vdd >     6.76754e+01   goal=   6.00000e+01 d=    3.00000e+00 neval= 173 2 OK
#   psrr_vss >     7.02570e+01   goal=   6.00000e+01 d=    3.00000e+00 neval= 146 1 OK
#     slewdn >     9.72379e+06   goal=   2.00000e+06 d=    2.99960e+00 neval= 516 4 OK
#     slewup >     9.20416e+06   goal=   2.00000e+06 d=    2.99347e+00 neval= 288 3 OK
#      swing >     1.17429e+00   goal=   1.00000e+00 d=    3.00000e+00 neval= 131 1 OK
#     tsetdn <     1.51035e-07   goal=   1.00000e-06 d=    3.00004e+00 neval= 315 1 OK
#     tsetup <     1.73767e-07   goal=   1.00000e-06 d=    3.00000e+00 neval= 122 1 OK
#       ugbw >     1.09486e+07   goal=   1.00000e+07 d=    3.00000e+00 neval= 125 1 OK
# vds_drv[0] >     5.77604e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 115 1 OK
# vds_drv[1] >     5.67590e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 115 1 OK
# vds_drv[2] >     2.76066e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 117 1 OK
# vds_drv[3] >     3.40602e-02   goal=   0.00000e+00 d=    3.00000e+00 neval= 110 1 OK
# vds_drv[4] >     5.98054e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 117 1 OK
# vds_drv[5] >     3.02938e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 112 1 OK
# vds_drv[6] >     3.06353e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 110 1 OK
# vds_drv[7] >     6.83404e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 123 1 OK
# vgs_drv[0] >     2.85171e-02   goal=   0.00000e+00 d=    3.00000e+00 neval= 111 1 OK
# vgs_drv[1] >     2.86526e-02   goal=   0.00000e+00 d=    3.00000e+00 neval= 112 1 OK
# vgs_drv[2] >     1.79795e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 115 1 OK
# vgs_drv[3] >     1.45694e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 111 1 OK
# vgs_drv[4] >     1.79476e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 112 1 OK
# vgs_drv[5] >     1.30405e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 110 1 OK
# vgs_drv[6] >     1.30405e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 110 1 OK
# vgs_drv[7] >     1.07483e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 113 1 OK
#         area  <  9.000e-09    |      2.372e-10    nom : -8.76e-05
#         cmrr  >  6.000e+01    |      7.935e+01    nom : -3.22e-07
#         gain  >  6.000e+01    |      6.729e+01 wc_1_psrr_vdd_lower : -1.22e-07
#         isup  <  1.000e-03    |      1.880e-04    nom : -8.12e-07
#       out_op  >  -1.250e-02   |     -1.237e-02 wc_3_out_op_lower : -1.03e-08
#       out_op  <  1.250e-02    |      1.182e-02 wc_2_out_op_upper : -5.42e-08
#     overshdn  <  1.500e-01    |      6.237e-02 wc_2_overshdn_upper : -5.84e-07
#     overshup  <  1.500e-01    |      1.024e-01 wc_2_overshup_upper : -3.17e-07
#     ph_slope  <  0.000e+00    |     -0.000e+00    nom : 0
#           pm  >  5.000e+01    |      6.431e+01 wc_2_pm_lower : -2.86e-07
#     psrr_vdd  >  6.000e+01    |      6.771e+01 wc_1_psrr_vdd_lower : -1.28e-07
#     psrr_vss  >  6.000e+01    |      8.486e+01    nom : -4.14e-07
#       slewdn  >  2.000e+06    |      1.104e+07    nom : -4.52e-06
#       slewup  >  2.000e+06    |      1.045e+07    nom : -4.23e-06
#        swing  >  1.000e+00    |      1.316e+00    nom : -3.16e-07
#       tsetdn  <  1.000e-06    |      1.428e-07    nom : -8.57e-07
#       tsetup  <  1.000e-06    |      1.605e-07    nom : -8.39e-07
#         ugbw  >  1.000e+07    |      1.120e+07 wc_2_ugbw_lower : -1.2e-07
#      vds_drv  >  0.000e+00    |      1.493e-01    nom : -0.00463
#      vgs_drv  >  0.000e+00    |      4.345e-02    nom : -0.00114
