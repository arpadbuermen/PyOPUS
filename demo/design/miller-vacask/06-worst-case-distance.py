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
#       cmrr >     6.00000e+01 wc=    5.99821e+01 wcd=    5.65606e+00 neval= 493 2 OK
#       gain >     6.00000e+01 wc=    5.99999e+01 wcd=    3.79700e+00 neval= 287 1 OK
#       isup <     1.00000e-03 wc=    1.65910e-04 wcd=    2.64575e+01 neval= 410 2 SENS+
#     out_op >    -1.25000e-02 wc=   -1.25046e-02 wcd=    1.11106e+00 neval= 287 1 OK
#     out_op <     1.25000e-02 wc=    1.25000e-02 wcd=    2.27275e+00 neval= 246 1 OK
#   overshdn <     1.50000e-01 wc=    1.50160e-01 wcd=    9.43305e+00 neval= 809 2 OK
#   overshup <     1.50000e-01 wc=    1.28472e-01 wcd=    2.63603e+01 neval= 366 2 OUTSIDE+
#   ph_slope <     0.00000e+00 wc=   -0.00000e+00 wcd=    0.00000e+00 neval= 137 1 SENS0
#         pm >     5.00000e+01 wc=    4.99919e+01 wcd=    1.43885e+01 neval= 243 1 OK
#   psrr_vdd >     6.00000e+01 wc=    5.99940e+01 wcd=    2.67064e+00 neval= 223 1 OK
#   psrr_vss >     6.00000e+01 wc=    5.99930e+01 wcd=    5.61197e+00 neval= 308 2 OK
#     slewdn >     2.00000e+06 wc=    4.16403e+06 wcd=    2.73623e+01 neval=1886 5 OUTSIDE+
#     slewup >     2.00000e+06 wc=    4.24478e+06 wcd=    2.62840e+01 neval= 419 1 OUTSIDE+
#      swing >     1.00000e+00 wc=    1.02518e+00 wcd=    2.23012e+01 neval= 232 1 OUTSIDE+
#     tsetdn <     1.00000e-06 wc=    2.26909e-07 wcd=    2.21338e+01 neval= 216 2 SENS+
#     tsetup <     1.00000e-06 wc=    2.62702e-07 wcd=    2.09363e+01 neval= 217 1 SENS+
#       ugbw >     1.00000e+07 wc=    9.99659e+06 wcd=    1.31110e+01 neval= 631 2 OK
# vds_drv[0] >     0.00000e+00 wc=    1.40620e-01 wcd=    1.73205e+01 neval= 131 1 OUTSIDE+
# vds_drv[1] >     0.00000e+00 wc=    3.46203e-04 wcd=    1.67257e+01 neval= 147 1 OK
# vds_drv[2] >     0.00000e+00 wc=    7.47976e-02 wcd=    1.00000e+01 neval= 133 1 OUTSIDE+
# vds_drv[3] >     0.00000e+00 wc=   -3.24188e-04 wcd=    7.42543e+00 neval= 158 1 OK
# vds_drv[4] >     0.00000e+00 wc=    4.81821e-01 wcd=    2.23607e+01 neval= 236 2 OUTSIDE+
# vds_drv[5] >     0.00000e+00 wc=    7.36187e-02 wcd=    1.00000e+01 neval= 113 1 OUTSIDE+
# vds_drv[6] >     0.00000e+00 wc=    1.18393e-01 wcd=    1.41421e+01 neval= 118 1 OUTSIDE+
# vds_drv[7] >     0.00000e+00 wc=    4.59745e-01 wcd=    2.23607e+01 neval= 191 1 SENS+
# vgs_drv[0] >     0.00000e+00 wc=   -1.23985e-07 wcd=    4.04333e+00 neval= 341 1 OK
# vgs_drv[1] >     0.00000e+00 wc=   -2.39149e-05 wcd=    4.52228e+00 neval= 218 1 OK
# vgs_drv[2] >     0.00000e+00 wc=    9.09823e-02 wcd=    1.27425e+01 neval= 140 1 OUTSIDE+
# vgs_drv[3] >     0.00000e+00 wc=    3.71629e-02 wcd=    1.96746e+01 neval= 128 1 OUTSIDE+
# vgs_drv[4] >     0.00000e+00 wc=    7.56588e-02 wcd=    1.93185e+01 neval= 192 1 OUTSIDE+
# vgs_drv[5] >     0.00000e+00 wc=    9.86223e-03 wcd=    2.00000e+01 neval= 215 2 OUTSIDE+
# vgs_drv[6] >     0.00000e+00 wc=    1.05846e-02 wcd=    2.00002e+01 neval= 228 2 OUTSIDE+
# vgs_drv[7] >     0.00000e+00 wc=    8.58691e-02 wcd=    2.00000e+01 neval= 577 2 OUTSIDE+
