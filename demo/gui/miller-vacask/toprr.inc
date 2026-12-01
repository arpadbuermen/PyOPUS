// Created manually from Spice Opus netlist, VACASK

x1 (inp inn net001 vdd vss) miller
vdd1 (vdd 0) vsource dc=vdd/2 mag=acvdd
r2 (out inn) resistor r=rfb
vcom1 (com 0) vsource dc=0 mag=accom
vdif1 (inp com) vsource dc=0 mag=0
cl1 (net001 0) capacitor c=cload
e1 (out 0 net001 0) vcvs gain=1
rl1 (net001 0) resistor r=rload
vss1 (vss 0) vsource dc=-vdd/2 mag=acvss
cin1 (inn com) capacitor c=cin
