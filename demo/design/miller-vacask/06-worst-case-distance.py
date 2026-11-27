# Worst case distance

from definitions import *
from pyopus.design.wcd import WorstCaseDistance
# If MPI is imported an application not using MPI will behave correctly
# (i.e. only slot 0 will run the program) even when started with mpirun/mpiexec
from pyopus.parallel.mpi import MPI
from pyopus.parallel.cooperative import cOS
import sys

# Script arguments 
#   noop computes worst case without operating parameters (assumed initial)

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
	
	# Create corner with the Monte Carlo model
	corners={
		'mc': {
			'params': {}, 
			'modules': [ 'mc' ]
		}
	}

	if len(sys.argv)>1 and sys.argv[1]=="noop":
		# No operating parameters
		# Add operating parameters to corner
		corners['mc']['params'].update({
			name: v['init'] for name, v in opParams.items()
		})
		opParams = {}
		
	# Worst case performances (skip area)
	wcList=list(measures.keys())
	wcList.sort()
	wcList.remove('area')

	# wcList = [ 'swing' ]
	
	# Prepare parallel environment
	cOS.setVM(MPI(mirrorMap={'*':'.'}))
	
	# 3-sigma worst case
	wc=WorstCaseDistance(
		heads, analyses, measures, corners, statParams, opParams, variables=variables, 
		fixedParams=atDesign, 
		stepTol=0.01,  # Try 0.0001
		sigmaBox=10, 
		debug=2, 
		spawnerLevel=0
	)
	wcresults, analysisCount = wc(wcList)
	# wcresults, analysisCount = wc(['vgs_drv'])
	# wcresults, analysisCount = wc(['cmrr', 'vgs_drv'])
	# wcresults, analysisCount = wc(['cmrr'])
	# wcresults, analysisCount = wc(['ugbw'])
	# wcresults, analysisCount = wc(['vgs_drv'])
	
	print(wc.formatResults())
	print(wc.analysisCount)
	
	# Finalize cOS parallel environment
	cOS.finalize()

# Result
# All parameters
#       cmrr >     6.00000e+01 wc=    5.99808e+01 wcd=    2.78017e+00 neval= 121 1 OK
#       gain >     6.00000e+01 wc=    6.09606e+01 wcd=    1.73206e+01 neval= 178 2 OUTSIDE+
#       isup <     1.00000e-03 wc=    2.31746e-04 wcd=    2.48183e+01 neval= 218 1 SENS+
#     out_op >    -1.25000e-02 wc=   -1.25008e-02 wcd=    1.30110e+00 neval= 116 1 OK
#     out_op <     1.25000e-02 wc=    1.25000e-02 wcd=    1.85152e+00 neval= 115 1 OK
#   overshdn <     1.50000e-01 wc=    1.50084e-01 wcd=    1.44942e+01 neval= 335 1 OK
#   overshup <     1.50000e-01 wc=    1.50035e-01 wcd=    1.12612e+01 neval= 702 2 OK
#   ph_slope <     0.00000e+00 wc=   -0.00000e+00 wcd=    0.00000e+00 neval= 137 1 SENS0
#         pm >     5.00000e+01 wc=    4.99933e+01 wcd=    8.89158e+00 neval= 181 1 OK
#   psrr_vdd >     6.00000e+01 wc=    5.99730e+01 wcd=    1.02056e+01 neval= 435 2 OK
#   psrr_vss >     6.00000e+01 wc=    5.99867e+01 wcd=    2.67589e+00 neval= 121 1 OK
#     slewdn >     2.00000e+06 wc=    1.77840e+07 wcd=    2.31401e+01 neval= 419 4 OUTSIDE+
#     slewup >     2.00000e+06 wc=    5.02999e+06 wcd=    3.24580e+01 neval= 322 2 OUTSIDE+
#      swing >     1.00000e+00 wc=    9.99576e-01 wcd=    1.08618e+01 neval= 141 1 OK
#     tsetdn <     1.00000e-06 wc=    8.41779e-08 wcd=    2.68758e+01 neval= 376 1 SENS+
#     tsetup <     1.00000e-06 wc=    1.63227e-07 wcd=    2.51183e+01 neval= 404 2 OUTSIDE+
#       ugbw >     1.00000e+07 wc=    1.22725e+07 wcd=    2.86716e+01 neval= 663 2 OUTSIDE+
# vds_drv[0] >     0.00000e+00 wc=    5.76485e-02 wcd=    1.73206e+01 neval= 227 2 OUTSIDE+
# vds_drv[1] >     0.00000e+00 wc=   -6.40022e-04 wcd=    1.54281e+01 neval= 141 1 OK
# vds_drv[2] >     0.00000e+00 wc=    8.05965e-02 wcd=    1.00000e+01 neval= 122 1 OUTSIDE+
# vds_drv[3] >     0.00000e+00 wc=   -4.40709e-04 wcd=    3.10851e+00 neval= 139 1 OK
# vds_drv[4] >     0.00000e+00 wc=    4.38274e-01 wcd=    2.42972e+01 neval= 149 1 SENS+
# vds_drv[5] >     0.00000e+00 wc=    7.77519e-02 wcd=    1.00000e+01 neval= 113 1 OUTSIDE+
# vds_drv[6] >     0.00000e+00 wc=    1.09603e-01 wcd=    1.41421e+01 neval= 121 1 OUTSIDE+
# vds_drv[7] >     0.00000e+00 wc=    4.01996e-01 wcd=    2.23607e+01 neval= 250 1 SENS+
# vgs_drv[0] >     0.00000e+00 wc=   -6.37496e-05 wcd=    9.36491e+00 neval= 270 1 OK
# vgs_drv[1] >     0.00000e+00 wc=   -1.72774e-06 wcd=    1.04752e+01 neval= 331 1 OK
# vgs_drv[2] >     0.00000e+00 wc=    1.38052e-01 wcd=    1.35316e+01 neval= 135 1 OUTSIDE+
# vgs_drv[3] >     0.00000e+00 wc=    1.25590e-01 wcd=    2.00000e+01 neval= 129 1 OUTSIDE+
# vgs_drv[4] >     0.00000e+00 wc=    1.27375e-01 wcd=    1.95970e+01 neval= 159 1 OUTSIDE+
# vgs_drv[5] >     0.00000e+00 wc=    5.27653e-02 wcd=    2.23440e+01 neval= 239 2 OUTSIDE+
# vgs_drv[6] >     0.00000e+00 wc=    6.18243e-02 wcd=    2.23315e+01 neval= 256 2 OUTSIDE+
# vgs_drv[7] >     0.00000e+00 wc=    1.24531e-01 wcd=    1.41421e+01 neval= 208 2 OUTSIDE+
