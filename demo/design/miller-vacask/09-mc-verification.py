# Monte Carlo verification of yiled

from definitions import *
from pyopus.design.mc import MonteCarlo
from pyopus.design.wc import WorstCase
from pyopus.design.wcd import WorstCaseDistance
from pyopus.evaluator.aggregate import formatParameters
# If MPI is imported an application not using MPI will behave correctly
# (i.e. only slot 0 will run the program) even when started with mpirun/mpiexec
from pyopus.parallel.mpi import MPI
from pyopus.parallel.cooperative import cOS
import sys

# Script arguments
#   noop computes worst case without operating parameters (assumed initial values)

if __name__=='__main__':
	# Result of yield targeting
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

	# Worst case performances (skip area, transistor op conditions, and auxiliary measures)
	wcList=list(measures.keys())
	wcList.sort()
	wcList.remove('area')
	wcList.remove('vgs_drv')
	wcList.remove('vds_drv')
	wcList.remove('gain_com')
	wcList.remove('gain_vdd')
	wcList.remove('gain_vss')
	wcList.remove('ph_slope')

	# Prepare parallel environment
	cOS.setVM(MPI(mirrorMap={'*':'.'}))

	# Set up a corner
	corners={
		'mc': {
			'params': {},
			'modules': [ 'mc' ]
		},
	}

	if len(sys.argv)>1 and sys.argv[1]=="noop":
		# No operating parameters
		corners['mc']['params'].update({
			name: v['init'] for name, v in opParams.items()
		})
		opParams = {}

	# Verify yield with Monte-Carlo
	mc=MonteCarlo(
		heads, analyses, measures, corners,
		statParams, opParams, atDesign,
		variables=variables, debug=2,
		nSamples=10000,
		spawnerLevel=1,
		wcOptions={'evaluatorOptions': {'debug': 0}}
	)
	results, anCount = mc(wcList)
	print(mc.formatResults())
	print(anCount)

	# Verify yield with worst case distances
	# wcd=WorstCaseDistance(
	# 	heads, analyses, measures, statParams, opParams, variables=variables,
	# 	fixedParams=atDesign,
	# 	debug=1,
	# 	spawnerLevel=1
	# )
	# res, anCount = wcd(wcList)
	# print(wcd.formatResults())
	# print(anCount)

	# Verify yield with worst case analysis
	#wc=WorstCase(
	#	heads, analyses, measures, statParams, opParams, variables=variables,
	#	fixedParams=atDesign, beta=3.0,
	#	debug=1,
	#	spawnerLevel=1
	#)
	#res, anCount = wc(wcList)
	#print(wc.formatResults())
	#print(anCount)

	# Finalize cOS parallel environment
	cOS.finalize()

	# beta=3, expected yield for a single spec: 0.99865
	# Specs near boundary: 4
	# Lower bound for yield: 1-4*(1-0.99865)=0.9946
	# Upper bound for yield: 0.99865

	# Result, after yield targetting (beta=3)
	#       cmrr >    6.00000e+01 yield=   1.00000e+00 = 1-   0.00000e+00 feasible=10000 failed=   0
	#       gain >    6.00000e+01 yield=   1.00000e+00 = 1-   0.00000e+00 feasible=10000 failed=   0
	#       isup <    1.00000e-03 yield=   1.00000e+00 = 1-   0.00000e+00 feasible=10000 failed=   0
	#     out_op <    1.25000e-02 yield=   9.99100e-01 = 1-   9.00000e-04 feasible=9991 failed=   0
	#     out_op >   -1.25000e-02 yield=   9.99900e-01 = 1-   1.00000e-04 feasible=9999 failed=   0
	#   overshdn <    1.50000e-01 yield=   1.00000e+00 = 1-   0.00000e+00 feasible=10000 failed=   0
	#   overshup <    1.50000e-01 yield=   9.99700e-01 = 1-   3.00000e-04 feasible=9997 failed=   0
	#         pm >    5.00000e+01 yield=   1.00000e+00 = 1-   0.00000e+00 feasible=10000 failed=   0
	#   psrr_vdd >    6.00000e+01 yield=   1.00000e+00 = 1-   0.00000e+00 feasible=10000 failed=   0
	#   psrr_vss >    6.00000e+01 yield=   1.00000e+00 = 1-   0.00000e+00 feasible=10000 failed=   0
	#     slewdn >    2.00000e+06 yield=   1.00000e+00 = 1-   0.00000e+00 feasible=10000 failed=   0
	#     slewup >    2.00000e+06 yield=   1.00000e+00 = 1-   0.00000e+00 feasible=10000 failed=   0
	#      swing >    1.00000e+00 yield=   1.00000e+00 = 1-   0.00000e+00 feasible=10000 failed=   0
	#     tsetdn <    1.00000e-06 yield=   1.00000e+00 = 1-   0.00000e+00 feasible=10000 failed=   0
	#     tsetup <    1.00000e-06 yield=   1.00000e+00 = 1-   0.00000e+00 feasible=10000 failed=   0
	#       ugbw >    1.00000e+07 yield=   9.99300e-01 = 1-   7.00000e-04 feasible=9993 failed=   0
	#
	# total yield=   9.98000e-01 = 1-   2.00000e-03
