# Worst case analysis

from definitions import *
from pyopus.design.wc import WorstCase
# If MPI is imported an application not using MPI will behave correctly
# (i.e. only slot 0 will run the program) even when started with mpirun/mpiexec
from pyopus.parallel.mpi import MPI
from pyopus.parallel.cooperative import cOS
import sys

# Script arguments 
#   noop computes worst case without operating parameters (assumed initial)
#   nostat computes worst case without statistical parameters (assumed 0)
#   noopstat computes only the initial evaluation

if __name__=='__main__':
	atDesign={
		# Result of design across corners
		  'c_out':   2.8852280372378700e-13,
         'diff_l':   5.3402853484692797e-07,
         'diff_w':   3.4563993027893283e-06,
         'load_l':   1.1056578407889578e-06,
         'load_w':   7.6899353417584054e-06,
         'mirr_l':   1.5263724437476222e-06,
        'mirr_ld':   1.9439720378813730e-06,
         'mirr_w':   2.8786112532651236e-05,
        'mirr_wd':   3.4300615708270389e-06,
        'mirr_wo':   2.8077758932523003e-05,
          'out_l':   4.6535509942194506e-07,
          'out_w':   1.8937265041871830e-05,
          'r_out':   5.8714657978723162e+03,
	}
	
	# Create corner with the Monte Carlo model, defined for all heads
	corners={
		'mc': {
			'params': {}, 
			'modules': [ 'mc' ]
		},
	}

	if len(sys.argv)>1 and sys.argv[1]=="noop":
		# No operating parameters
		# Add operating parameters to corner
		corners['mc']['params'].update({
			name: v['init'] for name, v in opParams.items()
		})
		opParams = {}
	elif len(sys.argv)>1 and sys.argv[1]=="nostat":
		# No statistical parameters
		corners['mc']['params'].update({
			name: 0.0 for name in statParams.keys()
		})
		statParams = {}
	elif len(sys.argv)>1 and sys.argv[1]=="noopstat":
		# No operating nor statistical parameters
		corners['mc']['params'].update({
			name: v['init'] for name, v in opParams.items()
		})
		opParams = {}
		corners['mc']['params'].update({
			name: 0.0 for name in statParams.keys()
		})
		statParams = {}
	
	# Worst case performances (skip area)
	wcList=list(measures.keys())
	wcList.sort()
	wcList.remove('area')

	# wcList = [ 'swing' ]
	
	# Prepare parallel environment
	cOS.setVM(MPI(mirrorMap={'*':'.'}, debug=0))
	
	# 3-sigma worst case
	wc=WorstCase(
		heads, analyses, measures, corners, statParams, opParams, variables=variables, 
		fixedParams=atDesign, 
		beta=3.0, sigmaBox=10, 
		stepTol=0.01, 
		debug=4, 
		screenOptions={'debug': 1}, 
		spawnerLevel=0
	)
	wcresults, analysisCount = wc(wcList)
	# wcresults, analysisCount = wc(['vgs_drv'])
	# wcresults, analysisCount = wc(['cmrr', 'vgs_drv'])
	# wcresults, analysisCount = wc(['cmrr'])
	
	print(wc.formatResults())
	print(wc.analysisCount)
	
	# Finalize cOS parallel environment
	cOS.finalize()

# Result	
# All parameters
#       cmrr >     5.88946e+01 o goal=   6.00000e+01 d=    3.00000e+00 neval= 122 1 OK
#       gain >     6.34019e+01   goal=   6.00000e+01 d=    3.00000e+00 neval= 167 2 OK
#       isup <     2.12318e-04   goal=   1.00000e-03 d=    3.00000e+00 neval= 118 1 OK
#     out_op >    -2.57272e-02 o goal=  -1.25000e-02 d=    3.00000e+00 neval= 115 1 OK
#     out_op <     2.14658e-02 o goal=   1.25000e-02 d=    3.00000e+00 neval= 116 1 OK
#   overshdn <     5.61998e-02   goal=   1.50000e-01 d=    2.99872e+00 neval= 208 1 OK
#   overshup <     9.71581e-02   goal=   1.50000e-01 d=    3.00000e+00 neval= 308 2 OK
#   ph_slope <    -0.00000e+00   goal=   0.00000e+00 d=    0.00000e+00 neval= 201 1 OK
#         pm >     6.07656e+01   goal=   5.00000e+01 d=    3.00000e+00 neval= 120 1 OK
#   psrr_vdd >     6.24402e+01   goal=   6.00000e+01 d=    3.00000e+00 neval= 115 1 OK
#   psrr_vss >     5.84101e+01 o goal=   6.00000e+01 d=    3.00000e+00 neval= 114 1 OK
#     slewdn >     2.70528e+07   goal=   2.00000e+06 d=    2.99564e+00 neval= 449 3 OK
#     slewup >     2.61915e+07   goal=   2.00000e+06 d=    2.99649e+00 neval= 261 2 OK
#      swing >     1.14043e+00   goal=   1.00000e+00 d=    3.00000e+00 neval= 120 1 OK
#     tsetdn <     3.97635e-08   goal=   1.00000e-06 d=    3.00019e+00 neval= 265 1 OK
#     tsetup <     6.27491e-08   goal=   1.00000e-06 d=    3.00000e+00 neval= 128 1 OK
#       ugbw >     3.00642e+07   goal=   1.00000e+07 d=    3.00000e+00 neval= 131 1 OK
# vds_drv[0] >     5.93367e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 115 1 OK
# vds_drv[1] >     5.21025e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 115 1 OK
# vds_drv[2] >     2.67957e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 117 1 OK
# vds_drv[3] >    -3.50673e-04 o goal=   0.00000e+00 d=    3.00000e+00 neval= 109 1 OK
# vds_drv[4] >     6.03727e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 117 1 OK
# vds_drv[5] >     3.12981e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 112 1 OK
# vds_drv[6] >     3.76282e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 111 1 OK
# vds_drv[7] >     6.36968e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 123 1 OK
# vgs_drv[0] >     1.29451e-02   goal=   0.00000e+00 d=    3.00000e+00 neval= 114 1 OK
# vgs_drv[1] >     1.40925e-02   goal=   0.00000e+00 d=    3.00000e+00 neval= 117 1 OK
# vgs_drv[2] >     1.63925e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 116 1 OK
# vgs_drv[3] >     1.69574e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 116 1 OK
# vgs_drv[4] >     1.63706e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 111 1 OK
# vgs_drv[5] >     1.37654e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 111 1 OK
# vgs_drv[6] >     1.37671e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 117 1 OK
# vgs_drv[7] >     1.56843e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 184 2 OK
