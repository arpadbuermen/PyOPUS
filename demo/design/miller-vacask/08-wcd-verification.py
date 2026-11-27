# Worst case distance

from definitions import *
from pyopus.design.wcd import WorstCaseDistance
from pyopus.design.wc import WorstCase
# If MPI is imported an application not using MPI will behave correctly
# (i.e. only slot 0 will run the program) even when started with mpirun/mpiexec
from pyopus.parallel.mpi import MPI
from pyopus.parallel.cooperative import cOS


if __name__=='__main__':
	atDesign={
		# After yield targetting (beta=3)
		   'c_out':   1.4739838359236524e-12,
		  'diff_l':   1.2597285445283963e-06,
		  'diff_w':   8.3994794217393806e-06,
		  'load_l':   1.4542805302185916e-06,
		  'load_w':   2.6523080118957069e-05,
		  'mirr_l':   2.9367139787006403e-07,
		 'mirr_ld':   6.8538391906549866e-07,
		  'mirr_w':   2.4958809730416396e-05,
		 'mirr_wd':   5.2541110540036641e-06,
		 'mirr_wo':   1.3424657533961084e-05,
		   'out_l':   3.1611399240262771e-07,
		   'out_w':   4.8640988318250056e-05,
		   'r_out':   2.9094882070389526e+03,
	}
	
	# Create corner with the Monte Carlo model
	corners={
		'mc': {
			'params': {}, 
			'modules': [ 'mc' ]
		}
	}
		
	# Worst case performances (skip area, phase slope)
	wcList=list(measures.keys())
	wcList.sort()
	wcList.remove('area')
	wcList.remove('ph_slope')
		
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

# Result of yield targeting (WCD)
#       cmrr >     6.00000e+01 wc=    5.99873e+01 wcd=    5.48185e+00 neval= 566 2 OK
#       gain >     6.00000e+01 wc=    6.15465e+01 wcd=    2.23583e+01 neval= 401 2 OUTSIDE+
#       isup <     1.00000e-03 wc=    2.51020e-04 wcd=    1.98378e+01 neval= 151 1 SENS+
#     out_op >    -1.25000e-02 wc=   -1.25000e-02 wcd=    4.07202e+00 neval= 222 1 OK
#     out_op <     1.25000e-02 wc=    1.25002e-02 wcd=    3.18818e+00 neval= 116 1 OK
#   overshdn <     1.50000e-01 wc=    1.50082e-01 wcd=    9.78044e+00 neval= 402 2 OK
#   overshup <     1.50000e-01 wc=    1.50073e-01 wcd=    3.49173e+00 neval=1141 2 OK
#         pm >     5.00000e+01 wc=    6.79576e+01 wcd=    2.27487e+01 neval= 262 1 SENS+
#   psrr_vdd >     6.00000e+01 wc=    6.31996e+01 wcd=    2.44612e+01 neval= 293 2 OUTSIDE+
#   psrr_vss >     6.00000e+01 wc=    6.00341e+01 wcd=    1.62540e+01 neval=2372 3 OK
#     slewdn >     2.00000e+06 wc=    5.77272e+06 wcd=    2.42185e+01 neval= 264 2 OUTSIDE+
#     slewup >     2.00000e+06 wc=    2.92613e+06 wcd=    2.11049e+01 neval= 289 2 OUTSIDE+
#      swing >     1.00000e+00 wc=    1.27874e+00 wcd=    2.09225e+01 neval= 226 1 SENS+
#     tsetdn <     1.00000e-06 wc=    2.39872e-07 wcd=    2.19732e+01 neval= 322 2 SENS+
#     tsetup <     1.00000e-06 wc=    3.23638e-07 wcd=    2.42548e+01 neval= 321 2 OUTSIDE+
#       ugbw >     1.00000e+07 wc=    9.99478e+06 wcd=    3.38605e+00 neval= 116 1 OK
# vds_drv[0] >     0.00000e+00 wc=    1.69440e-02 wcd=    1.73205e+01 neval= 136 1 OUTSIDE+
# vds_drv[1] >     0.00000e+00 wc=    1.22138e-01 wcd=    1.73205e+01 neval= 129 1 OUTSIDE+
# vds_drv[2] >     0.00000e+00 wc=    1.38196e-01 wcd=    1.00000e+01 neval= 118 1 OUTSIDE+
# vds_drv[3] >     0.00000e+00 wc=   -4.94211e-04 wcd=    7.36375e+00 neval= 143 1 OK
# vds_drv[4] >     0.00000e+00 wc=    6.31550e-01 wcd=    2.55708e+01 neval= 246 2 SENS+
# vds_drv[5] >     0.00000e+00 wc=    6.44780e-02 wcd=    1.00000e+01 neval= 113 1 OUTSIDE+
# vds_drv[6] >     0.00000e+00 wc=    4.59280e-03 wcd=    1.00000e+01 neval= 111 1 OUTSIDE+
# vds_drv[7] >     0.00000e+00 wc=    6.27426e-01 wcd=    2.64460e+01 neval= 301 1 SENS+
# vgs_drv[0] >     0.00000e+00 wc=    1.04027e-02 wcd=    2.29491e+01 neval= 730 1 OUTSIDE+
# vgs_drv[1] >     0.00000e+00 wc=    1.53525e-02 wcd=    2.00558e+01 neval= 141 1 OUTSIDE+
# vgs_drv[2] >     0.00000e+00 wc=    1.62506e-02 wcd=    1.11092e+01 neval= 143 1 OUTSIDE+
# vgs_drv[3] >     0.00000e+00 wc=    5.49543e-02 wcd=    1.73205e+01 neval= 126 1 OUTSIDE+
# vgs_drv[4] >     0.00000e+00 wc=   -9.64160e-05 wcd=    1.29098e+01 neval= 117 1 OK
# vgs_drv[5] >     0.00000e+00 wc=    4.93869e-02 wcd=    2.23607e+01 neval= 167 1 OUTSIDE+
# vgs_drv[6] >     0.00000e+00 wc=    4.93869e-02 wcd=    2.23607e+01 neval= 171 1 OUTSIDE+
# vgs_drv[7] >     0.00000e+00 wc=   -1.54876e-07 wcd=    1.72985e+01 neval= 197 1 OK
