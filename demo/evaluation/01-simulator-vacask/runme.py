# Test Vacask simulator interface

from pyopus.simulator import simulatorClass

if __name__=='__main__':
	# Job list for simulator
	jobList=[
		{	# First job - op analysis
			'name': 'dcop',
			'definitions': [
				{ 'file': 'cmos180n.lib', 'section': 'tm' },
				{ 'file': 'opamp.sim' }
			],
			'params': {
				'vdd': 1.8,
				'temperature': 25
			},
			'options': {
				'tran_method': 'trap'
			},
			'saves': [
			],
			'command': 'op()'
		},
		{	# Second job - op analysis with different temperature
			'name': 'dcop100',
			'definitions': [
				{ 'file': 'cmos180n.lib', 'section': 'tm' },
				{ 'file': 'opamp.sim' }
			],
			'params': {
				'vdd': 1.6,
				'temperature': 100
			},
			'options': {
				'tran_method': 'trap'
			},
			'saves': [
			],
			'command': 'op()'
		},
		{	# Third job - op analysis with different supply voltage
			'name': 'dcopv33',
			'definitions': [
				{ 'file': 'cmos180n.lib', 'section': 'tm' },
				{ 'file': 'opamp.sim' }
			],
			'params': {
				'vdd': 2.0,
				'temperature': 25
			},
			'options': {
				'tran_method': 'trap'
			},
			'saves': [
			],
			'command': 'op()'
		},
		{	# Fourth job - op analysis with different library
			'name': 'dcopff',
			'definitions': [
				{ 'file': 'cmos180n.lib', 'section': 'ws' },
				{ 'file': 'opamp.sim' }
			],
			'params': {
				'vdd': 2.0,
				'temperature': 25
			},
			'options': {
				'tran_method': 'trap'
			},
			'saves': [
			],
			'command': 'op()'
		},
		{	# Fifth job - op analysis with different library
			'name': 'dcopff100',
			'definitions': [
				{ 'file': 'cmos180n.lib', 'section': 'ws' },
				{ 'file': 'opamp.sim' }
			],
			'params': {
				'vdd': 2.0,
				'temperature': 100
			},
			'options': {
				'tran_method': 'trap'
			},
			'saves': [
			],
			'command': 'op()'
		}
	]

	# Input parameters
	inParams={
		'mirr_w': 7.46e-005,
		'mirr_l': 5.63e-007
	}

	# Create simulator
	sim=simulatorClass("Vacask")(debug=10)

	# Set job list and optimize it
	sim.setJobList(jobList)

	# Print optimized job groups
	ngroups=sim.jobGroupCount()
	print("\nJob Groups:")
	for i in range(ngroups):
		group=sim.jobGroup(i)
		gstr=''
		for j in group:
			gstr += f" {j} ({jobList[j]['name']}), "
		print(f"  {i}: {gstr}")

	print("")
	# Set input parameters
	sim.setInputParameters(inParams)

	# Go through all job groups, write file, run it and collect results
	for i in range(ngroups):
		# Run jobs in job group.
		(jobIndices, status)=sim.runJobGroup(i)

		print("")
		for j in jobIndices:
			# Job name
			jobName=jobList[j]['name']
			# Load results
			res=sim.readResults(j, status)
			# Print results
			if res is not None:
				print(f"Job {j} ({jobName}): Vout={(res.v('out').item()):e}")
			else:
				print(f"Job {j} ({jobName}): no results")
		print("")

	sim.cleanup()
