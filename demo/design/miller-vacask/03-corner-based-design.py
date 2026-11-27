# Sizing across corners

from definitions import *
from pyopus.design.cbd import CornerBasedDesign, generateCorners
from pyopus.evaluator.aggregate import formatParameters
# If MPI is imported an application not using MPI will behave correctly
# (i.e. only slot 0 will run the program) even when started with mpirun/mpiexec
from pyopus.parallel.mpi import MPI
from pyopus.parallel.cooperative import cOS


if __name__=='__main__':
	# Prepare statistical parameters dictionary with nominal values (0)
	nominalStat={ name: 0.0 for name, desc in statParams.items() }
	
	# Prepare operating parameters dictionary with nominal values
	nominalOp={ name: desc['init'] for name, desc in opParams.items() }
	
	# Prepare initial design parameters dictionary
	# Uncomment this if you want to use initial values from definitions.py
	# initialDesign={ name: desc['init'] for name, desc in designParams.items() }
	# Uncomment this if you want to use lower bounds for initial values of design parameters
	# initialDesign={ name: desc['lo'] for name, desc in designParams.items() }
	# Uncomment this if you want to use the result of nominal design as initial point
	# initialDesign={
	# 	# Result of nominal design (02-nominal-design.py)
	# 	  'c_out':   9.2112019550922851e-13,
    #      'diff_l':   3.8960570387698195e-07,
    #      'diff_w':   6.5704499401350909e-06,
    #      'load_l':   5.5767432572616485e-07,
    #      'load_w':   2.0248073308195346e-05,
    #      'mirr_l':   2.9110517809571247e-06,
    #     'mirr_ld':   2.7240521394699271e-06,
    #      'mirr_w':   2.4006964093292311e-05,
    #     'mirr_wd':   4.4030870425341843e-06,
    #     'mirr_wo':   9.6330029931899574e-06,
    #       'out_l':   8.2571273180473382e-07,
    #       'out_w':   2.0026914519476082e-05,
    #       'r_out':   2.7838273735736298e+03,
	# }
	# Uncomment this if you want to use the result of design across corners as initial point
	# initialDesign={
	# 	# Result of design across corners (this script)
	# 	  'c_out':   2.8852280372378700e-13,
    #      'diff_l':   5.3402853484692797e-07,
    #      'diff_w':   3.4563993027893283e-06,
    #      'load_l':   1.1056578407889578e-06,
    #      'load_w':   7.6899353417584054e-06,
    #      'mirr_l':   1.5263724437476222e-06,
    #     'mirr_ld':   1.9439720378813730e-06,
    #      'mirr_w':   2.8786112532651236e-05,
    #     'mirr_wd':   3.4300615708270389e-06,
    #     'mirr_wo':   2.8077758932523003e-05,
    #       'out_l':   4.6535509942194506e-07,
    #       'out_w':   1.8937265041871830e-05,
    #       'r_out':   5.8714657978723162e+03,
	# }

	# Prepare corners, cartesian product of 
	#   MOS model:    wp, ws, wo, and wz (named wp, ws, wo, and wz)
	#   voltages:     1.7 and 2.0        (named vl and vh)
	#   temperatures: 0 and 100          (named tl and th)
	corners, names = generateCorners(
		specs=[
			(
				'model', 'mos', 
				['wp', 'ws', 'wo', 'wz'], 
				['wp', 'ws', 'wo', 'wz']
			), 
			(
				'param', 'vdd', 
				[opParams['vdd']['lo'], opParams['vdd']['hi']], 
				['vl', 'vh'], 
			), 
			(
				'param', 'temperature', 
				[opParams['temperature']['lo'], opParams['temperature']['hi']], 
				['tl', 'th'], 
			), 
		], 
		heads=[ 'vacask' ],
	)
	
	# Add nominal corner (model tm, 1.8V, 25degC), defined for head vacask
	nominalCorner={
		('nom',('vacask',)): {
			'modules': [ 'tm' ], 
			'params': {
				'vdd': opParams['vdd']['init'], 
				'temperature': opParams['temperature']['init']
			}, 
		}
	}
	corners.update(nominalCorner)
	
	# Now we have 4x2x2+1=17 corners, print their names
	print("Corner names")
	print(sorted(corners.keys()))
	
	# Area should be evauated only in corner 'nom'
	measures['area']['corners']=[ 'nom' ]
	
	# Prepare parallel environment
	cOS.setVM(MPI(mirrorMap={'*':'.'}, persistentStorage=False))
	
	# Design it, nominal statistical parameters are treated as fixed parameters
	cbd=CornerBasedDesign(
		designParams, heads, analyses, measures, corners, 
		fixedParams=[nominalStat], variables=variables, norms={ 'area': 100e-12 }, 
		# tradeoff=1e-6, 
		# stepTol=1e-4, 
		initial=initialDesign, 
		method='global', 
		incrementalCorners=True, 
		evaluatorOptions={'debug': 0}, 
		debug=1
	)
	
	# Run optimization
	atDesign, aggregator, analysisCount = cbd()
	
	# Print design parameters and performance measures
	print(formatParameters(atDesign))
	print(aggregator.formatResults())
	
	# Finalize cOS parallel environment
	cOS.finalize()
	
# Result
#           c_out:   2.8852280372378700e-13
#          diff_l:   5.3402853484692797e-07
#          diff_w:   3.4563993027893283e-06
#          load_l:   1.1056578407889578e-06
#          load_w:   7.6899353417584054e-06
#          mirr_l:   1.5263724437476222e-06
#         mirr_ld:   1.9439720378813730e-06
#          mirr_w:   2.8786112532651236e-05
#         mirr_wd:   3.4300615708270389e-06
#         mirr_wo:   2.8077758932523003e-05
#           out_l:   4.6535509942194506e-07
#           out_w:   1.8937265041871830e-05
#           r_out:   5.8714657978723162e+03
