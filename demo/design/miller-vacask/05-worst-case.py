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
#       cmrr >     7.09683e+01   goal=   6.00000e+01 d=    2.99960e+00 neval= 546 2 OK
#       gain >     6.00971e+01   goal=   6.00000e+01 d=    3.00000e+00 neval= 114 1 OK
#       isup <     1.50698e-04   goal=   1.00000e-03 d=    3.00000e+00 neval= 116 1 OK
#     out_op >    -2.67360e-02 o goal=  -1.25000e-02 d=    3.00000e+00 neval= 112 1 OK
#     out_op <     1.85414e-02 o goal=   1.25000e-02 d=    3.00000e+00 neval= 115 1 OK
#   overshdn <     3.66951e-02   goal=   1.50000e-01 d=    2.98694e+00 neval= 240 1 OK
#   overshup <     3.09521e-02   goal=   1.50000e-01 d=    3.00000e+00 neval= 131 1 OK
#   ph_slope <    -0.00000e+00   goal=   0.00000e+00 d=    0.00000e+00 neval= 201 1 OK
#         pm >     7.33678e+01   goal=   5.00000e+01 d=    3.00000e+00 neval= 124 1 OK
#   psrr_vdd >     5.97896e+01 o goal=   6.00000e+01 d=    3.00000e+00 neval= 169 2 OK
#   psrr_vss >     7.32898e+01   goal=   6.00000e+01 d=    2.99205e+00 neval= 375 2 OK
#     slewdn >     1.22027e+07   goal=   2.00000e+06 d=    2.99647e+00 neval= 324 2 OK
#     slewup >     1.15282e+07   goal=   2.00000e+06 d=    2.99976e+00 neval= 227 2 OK
#      swing >     1.22620e+00   goal=   1.00000e+00 d=    3.00000e+00 neval= 117 1 OK
#     tsetdn <     9.18131e-08   goal=   1.00000e-06 d=    3.00000e+00 neval= 112 1 OK
#     tsetup <     8.82618e-08   goal=   1.00000e-06 d=    3.00000e+00 neval= 173 2 OK
#       ugbw >     1.56712e+07   goal=   1.00000e+07 d=    3.00000e+00 neval= 119 1 OK
# vds_drv[0] >     6.55396e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 115 1 OK
# vds_drv[1] >     5.61894e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 115 1 OK
# vds_drv[2] >     2.61712e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 117 1 OK
# vds_drv[3] >     6.86963e-02   goal=   0.00000e+00 d=    3.00000e+00 neval= 111 1 OK
# vds_drv[4] >     6.53690e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 117 1 OK
# vds_drv[5] >     3.07568e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 112 1 OK
# vds_drv[6] >     3.90415e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 111 1 OK
# vds_drv[7] >     6.74598e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 124 1 OK
# vgs_drv[0] >     1.83166e-03   goal=   0.00000e+00 d=    3.00000e+00 neval= 113 1 OK
# vgs_drv[1] >     4.15031e-03   goal=   0.00000e+00 d=    3.00000e+00 neval= 114 1 OK
# vgs_drv[2] >     1.10679e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 116 1 OK
# vgs_drv[3] >     8.18745e-02   goal=   0.00000e+00 d=    3.00000e+00 neval= 112 1 OK
# vgs_drv[4] >     1.10071e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 111 1 OK
# vgs_drv[5] >     5.80745e-02   goal=   0.00000e+00 d=    3.00000e+00 neval= 111 1 OK
# vgs_drv[6] >     5.81191e-02   goal=   0.00000e+00 d=    3.00000e+00 neval= 111 1 OK
# vgs_drv[7] >     1.24043e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 117 1 OK
