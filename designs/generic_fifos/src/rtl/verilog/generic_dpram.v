/////////////////////////////////////////////////////////////////////
////                                                             ////
////  Generic Dual-Port Synchronous RAM                          ////
////                                                             ////
////  Synthesizable version of the default ("generic") branch of ////
////  generic_dpram.v from the OpenCores generic_memories        ////
////  project (Richard Herveille), which the generic_fifos sim   ////
////  Makefile pulls in from ../../generic_memories.             ////
////                                                             ////
////  Differences to the original behavioural model:             ////
////   - output port 'do' renamed to 'dout' ('do' is a reserved  ////
////     SystemVerilog keyword; LibreLane parses in -sv mode)    ////
////   - no internal tri-state: 'oe' is accepted but unused      ////
////     (every instance in generic_fifos ties oe = rce = 1)     ////
////   - a read of the address being written returns the old    ////
////     contents instead of 'x' (read-before-write)            ////
////   - #1 delays and the print_ram debug task removed          ////
////  Vendor RAM branches are not included; for an ASIC replace  ////
////  this model by an SRAM macro with the same timing.          ////
////                                                             ////
/////////////////////////////////////////////////////////////////////

`include "timescale.v"

module generic_dpram(
	// Generic synchronous dual-port RAM interface
	rclk, rrst, rce, oe, raddr, dout,
	wclk, wrst, wce, we, waddr, di
);

	//
	// Default address and data buses width
	//
	parameter aw = 5;  // number of bits in address-bus
	parameter dw = 16; // number of bits in data-bus

	//
	// Generic synchronous double-port RAM interface
	//
	// read port
	input           rclk;  // read clock, rising edge trigger
	/* verilator lint_off UNUSEDSIGNAL */
	input           rrst;  // read port reset, active high (unused, as in the original model)
	input           oe;    // output enable, active high (unused, see header)
	input           wrst;  // write port reset, active high (unused, as in the original model)
	/* verilator lint_on UNUSEDSIGNAL */
	input           rce;   // read port chip enable, active high
	input  [aw-1:0] raddr; // read address
	output [dw-1:0] dout;  // data output

	// write port
	input          wclk;  // write clock, rising edge trigger
	input          wce;   // write port chip enable, active high
	input          we;    // write enable, active high
	input [aw-1:0] waddr; // write address
	input [dw-1:0] di;    // data input

	//
	// Module body
	//
	reg	[dw-1:0]	mem [0:(1<<aw)-1]; // RAM content
	reg	[dw-1:0]	do_reg;            // RAM data output register

	assign dout = do_reg;

	// read operation
	always @(posedge rclk)
		if (rce)
			do_reg <= mem[raddr];

	// write operation
	always @(posedge wclk)
		if (wce && we)
			mem[waddr] <= di;

endmodule
