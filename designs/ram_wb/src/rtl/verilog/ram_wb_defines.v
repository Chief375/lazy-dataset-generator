`ifndef RAM_WB_DEFINES_V
`define RAM_WB_DEFINES_V
`define RAM_WB_ADR_WIDTH 12
`define RAM_WB_MEM_SIZE 4096
`define RAM_WB_DAT_SIZE 32
// The RTL uses RAM_WB_DAT_WIDTH; it was only ever given on the command line
// (+define+RAM_WB_DAT_WIDTH+32, see the 2009 Makefile)
`define RAM_WB_DAT_WIDTH `RAM_WB_DAT_SIZE
`endif
