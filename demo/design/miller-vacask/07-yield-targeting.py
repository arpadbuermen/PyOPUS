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
#           c_out:   1.4739838359236524e-12
#          diff_l:   1.2597285445283963e-06
#          diff_w:   8.3994794217393806e-06
#          load_l:   1.4542805302185916e-06
#          load_w:   2.6523080118957069e-05
#          mirr_l:   2.9367139787006403e-07
#         mirr_ld:   6.8538391906549866e-07
#          mirr_w:   2.4958809730416396e-05
#         mirr_wd:   5.2541110540036641e-06
#         mirr_wo:   1.3424657533961084e-05
#           out_l:   3.1611399240262771e-07
#           out_w:   4.8640988318250056e-05
#           r_out:   2.9094882070389526e+03
#
#       cmrr >     6.90776e+01   goal=   6.00000e+01 d=    2.99997e+00 neval= 447 2 OK
#       gain >     6.51183e+01   goal=   6.00000e+01 d=    3.00000e+00 neval= 170 2 OK
#       isup <     1.90951e-04   goal=   1.00000e-03 d=    3.00000e+00 neval= 117 1 OK
#     out_op >    -9.22330e-03   goal=  -1.25000e-02 d=    3.00000e+00 neval= 110 1 OK
#     out_op <     1.18405e-02   goal=   1.25000e-02 d=    3.00000e+00 neval= 115 1 OK
#   overshdn <     1.05196e-01   goal=   1.50000e-01 d=    3.00482e+00 neval= 339 1 OK
#   overshup <     1.46819e-01   goal=   1.50000e-01 d=    2.99472e+00 neval= 755 3 OK
#         pm >     8.03211e+01   goal=   5.00000e+01 d=    3.00000e+00 neval= 124 1 OK
#   psrr_vdd >     7.09946e+01   goal=   6.00000e+01 d=    3.00000e+00 neval= 114 1 OK
#   psrr_vss >     7.36656e+01   goal=   6.00000e+01 d=    3.01580e+00 neval= 222 2 OK
#     slewdn >     1.01581e+07   goal=   2.00000e+06 d=    3.00000e+00 neval= 124 1 OK
#     slewup >     9.85968e+06   goal=   2.00000e+06 d=    3.00000e+00 neval= 119 1 OK
#      swing >     1.40014e+00   goal=   1.00000e+00 d=    3.00000e+00 neval= 117 1 OK
#     tsetdn <     1.72380e-07   goal=   1.00000e-06 d=    2.99763e+00 neval= 222 2 OK
#     tsetup <     1.88994e-07   goal=   1.00000e-06 d=    3.00000e+00 neval= 124 1 OK
#       ugbw >     1.01137e+07   goal=   1.00000e+07 d=    3.00000e+00 neval= 115 1 OK
# vds_drv[0] >     5.94759e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 115 1 OK
# vds_drv[1] >     6.50618e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 115 1 OK
# vds_drv[2] >     3.23494e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 119 1 OK
# vds_drv[3] >     6.05598e-02   goal=   0.00000e+00 d=    3.00000e+00 neval= 110 1 OK
# vds_drv[4] >     7.31048e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 119 1 OK
# vds_drv[5] >     2.99167e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 112 1 OK
# vds_drv[6] >     2.42879e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 110 1 OK
# vds_drv[7] >     7.50347e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 118 1 OK
# vgs_drv[0] >     5.96411e-02   goal=   0.00000e+00 d=    3.00000e+00 neval= 114 1 OK
# vgs_drv[1] >     5.91176e-02   goal=   0.00000e+00 d=    3.00000e+00 neval= 169 2 OK
# vgs_drv[2] >     2.95548e-02   goal=   0.00000e+00 d=    3.00000e+00 neval= 116 1 OK
# vgs_drv[3] >     9.58940e-02   goal=   0.00000e+00 d=    3.00000e+00 neval= 110 1 OK
# vgs_drv[4] >     2.83094e-02   goal=   0.00000e+00 d=    3.00000e+00 neval= 110 1 OK
# vgs_drv[5] >     1.21880e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 111 1 OK
# vgs_drv[6] >     1.21880e-01   goal=   0.00000e+00 d=    3.00000e+00 neval= 111 1 OK
# vgs_drv[7] >     3.79660e-02   goal=   0.00000e+00 d=    3.00000e+00 neval= 116 1 OK
#
#         area  <  9.000e-09    |      3.262e-10    nom : -8.67e-05
#         cmrr  >  6.000e+01    |      6.941e+01 wc_1_cmrr_lower : -1.57e-07
#         gain  >  6.000e+01    |      6.515e+01 wc_2_gain_lower : -8.59e-08
#         isup  <  1.000e-03    |      1.794e-04    nom : -8.21e-07
#       out_op  >  -1.250e-02   |     -8.994e-03 wc_1_out_op_lower : -2.8e-07
#       out_op  <  1.250e-02    |      1.184e-02 wc_4_out_op_upper : -5.29e-08
#     overshdn  <  1.500e-01    |      8.553e-02    nom : -4.3e-07
#     overshup  <  1.500e-01    |      1.471e-01 wc_3_overshup_upper : -1.93e-08
#     ph_slope  <  0.000e+00    |      0.000e+00    nom : 0
#           pm  >  5.000e+01    |      8.554e+01    nom : -7.11e-07
#     psrr_vdd  >  6.000e+01    |      7.371e+01    nom : -2.29e-07
#     psrr_vss  >  6.000e+01    |      8.432e+01 wc_1_psrr_vss_lower : -4.05e-07
#       slewdn  >  2.000e+06    |      1.179e+07    nom : -4.89e-06
#       slewup  >  2.000e+06    |      1.136e+07    nom : -4.68e-06
#        swing  >  1.000e+00    |      1.542e+00    nom : -5.42e-07
#       tsetdn  <  1.000e-06    |      1.539e-07    nom : -8.46e-07
#       tsetup  <  1.000e-06    |      1.649e-07    nom : -8.35e-07
#         ugbw  >  1.000e+07    |      1.011e+07 wc_2_ugbw_lower : -1.14e-08
#      vds_drv  >  0.000e+00    |      6.105e-02 wc_1_vds_drv_lower : -0.00486
#      vgs_drv  >  0.000e+00    |      4.076e-02    nom : -0.000697

