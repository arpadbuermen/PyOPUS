# Nominal design

from definitions import *
from pyopus.design.cbd import CornerBasedDesign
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
	initialDesign={ name: desc['init'] for name, desc in designParams.items() }
	# Uncomment this if you want to use the result of nominal design as initial point
	# initialDesign={
	# 	# Result of nominal design (this script)
	# 	  'c_out':   9.2112019550922851e-13,
	#        'diff_l':   3.8960570387698195e-07,
	#        'diff_w':   6.5704499401350909e-06,
	#        'load_l':   5.5767432572616485e-07,
	#        'load_w':   2.0248073308195346e-05,
	#        'mirr_l':   2.9110517809571247e-06,
	#       'mirr_ld':   2.7240521394699271e-06,
	#        'mirr_w':   2.4006964093292311e-05,
	#       'mirr_wd':   4.4030870425341843e-06,
	#       'mirr_wo':   9.6330029931899574e-06,
	#         'out_l':   8.2571273180473382e-07,
	#         'out_w':   2.0026914519476082e-05,
	#         'r_out':   2.7838273735736298e+03,
	# }

	# Prepare one corner, module 'tm', nominal op parameters, defined for all heads
	corners={
		'nom': {
			'params': nominalOp, 
			'modules': ['tm']
		}
	}
	
	# Prepare parallel environment
	cOS.setVM(MPI(mirrorMap={'*':'.'}))
	
	# Design it, nominal statistical parameters are treated as fixed parameters
	cbd=CornerBasedDesign(
		designParams, heads, analyses, measures, corners, 
		fixedParams=[nominalStat], variables=variables, norms={ 'area': 100e-12 }, 
		initial=initialDesign, 
		method='global', 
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
#           c_out:   9.2112019550922851e-13
#          diff_l:   3.8960570387698195e-07
#          diff_w:   6.5704499401350909e-06
#          load_l:   5.5767432572616485e-07
#          load_w:   2.0248073308195346e-05
#          mirr_l:   2.9110517809571247e-06
#         mirr_ld:   2.7240521394699271e-06
#          mirr_w:   2.4006964093292311e-05
#         mirr_wd:   4.4030870425341843e-06
#         mirr_wo:   9.6330029931899574e-06
#           out_l:   8.2571273180473382e-07
#           out_w:   2.0026914519476082e-05
#           r_out:   2.7838273735736298e+03
