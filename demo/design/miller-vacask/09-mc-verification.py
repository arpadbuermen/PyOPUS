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
		   'c_out':   9.5537235290798509e-13,
		  'diff_l':   1.0658148158983008e-06,
		  'diff_w':   6.5013057901064406e-06,
		  'load_l':   1.8508141777987862e-06,
		  'load_w':   1.7279146059387616e-05,
		  'mirr_l':   1.4093974490004466e-06,
		 'mirr_ld':   7.3743199883038955e-07,
		  'mirr_w':   2.2719257009593370e-05,
		 'mirr_wd':   1.6958385464233149e-06,
		 'mirr_wo':   1.7156644921472576e-05,
		   'out_l':   2.6680173515769919e-07,
		   'out_w':   1.1692244166193500e-05,
		   'r_out':   1.1678997023822742e+01,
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
	# Specs near boundary: 2
	# Lower bound for yield: 1-2*(1-0.99865)=0.99730
	# Upper bound for yield: 0.99865

	# Result, after yield targetting (beta=3)
	#       cmrr >    6.00000e+01 yield=   1.00000e+00 = 1-   0.00000e+00 feasible=10000 failed=   0
	#       gain >    6.00000e+01 yield=   1.00000e+00 = 1-   0.00000e+00 feasible=10000 failed=   0
	#       isup <    1.00000e-03 yield=   1.00000e+00 = 1-   0.00000e+00 feasible=10000 failed=   0
	#     out_op <    1.25000e-02 yield=   9.98500e-01 = 1-   1.50000e-03 feasible=9985 failed=   0
	#     out_op >   -1.25000e-02 yield=   9.99300e-01 = 1-   7.00000e-04 feasible=9993 failed=   0
	#   overshdn <    1.50000e-01 yield=   1.00000e+00 = 1-   0.00000e+00 feasible=10000 failed=   0
	#   overshup <    1.50000e-01 yield=   1.00000e+00 = 1-   0.00000e+00 feasible=10000 failed=   0
	#         pm >    5.00000e+01 yield=   1.00000e+00 = 1-   0.00000e+00 feasible=10000 failed=   0
	#   psrr_vdd >    6.00000e+01 yield=   1.00000e+00 = 1-   0.00000e+00 feasible=10000 failed=   0
	#   psrr_vss >    6.00000e+01 yield=   1.00000e+00 = 1-   0.00000e+00 feasible=10000 failed=   0
	#     slewdn >    2.00000e+06 yield=   1.00000e+00 = 1-   0.00000e+00 feasible=10000 failed=   0
	#     slewup >    2.00000e+06 yield=   1.00000e+00 = 1-   0.00000e+00 feasible=10000 failed=   0
	#      swing >    1.00000e+00 yield=   1.00000e+00 = 1-   0.00000e+00 feasible=10000 failed=   0
	#     tsetdn <    1.00000e-06 yield=   1.00000e+00 = 1-   0.00000e+00 feasible=10000 failed=   0
	#     tsetup <    1.00000e-06 yield=   1.00000e+00 = 1-   0.00000e+00 feasible=10000 failed=   0
	#       ugbw >    1.00000e+07 yield=   1.00000e+00 = 1-   0.00000e+00 feasible=10000 failed=   0
	# 
	# total yield=   9.97800e-01 = 1-   2.20000e-03
