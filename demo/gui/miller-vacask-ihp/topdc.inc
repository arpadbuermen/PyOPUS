// Created manually from Spice Opus netlist, VACASK

// vin1 waveform type is set by the vintype parameter.
// A pulse source has value val0 in op/dc analyses. Therefore vintype must be
// "dc" for op, dc, ac, and noise analyses (source value is dc=0, like in SPICE)
// and "pulse" for tran analyses.

x1 (inp inn net001 vdd vss) miller
vdd1 (vdd 0) vsource dc=vdd/2
r2 (out inn) resistor r=rfb
r1 (inn in) resistor r=rin
vcom1 (inp 0) vsource dc=0
vin1 (in inp) vsource type=vintype dc=0 mag=1 val0=lev1 val1=lev2 delay=tstart rise=tr fall=tf width=pw
cl1 (net001 0) capacitor c=cload
e1 (out 0 net001 0) vcvs gain=1
rl1 (net001 0) resistor r=rload
vss1 (vss 0) vsource dc=-vdd/2
