# Run from the local cache. No flash erase/program operations. Leave both cores under
# debugger control until the installed firmware has set up its UART.
gdb_port disabled
telnet_port disabled
tcl_port disabled
init
reset run
sleep 900
targets psoc6.cpu.cm0
halt
targets psoc6.cpu.cm4
halt
if {[mrw 0x406a0000] != 0x82000807 || [mrw 0xe000e014] != 99999 || [mrw 0x40300054] != 0x1212} {
    reset run
    error "Unexpected startup clock or UART configuration"
}
load_image capture.bin 0x080e0000 bin
verify_image capture.bin 0x080e0000 bin
reg primask 1
reg control 0
reg xpsr 0x01000000
reg msp 0x080f0000
reg psp 0x080f0000
resume 0x080e0000
sleep 500
targets
shutdown
