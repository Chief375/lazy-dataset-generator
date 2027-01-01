// Stand-in for the Xilinx CoreGen DCM wrapper d_DCM (50 MHz in, 64 MHz out on the board). For an ASIC
// flow the 64 MHz domain is fed from the input clock; CLK180_64MHZ is its inverse and LOCKED is held high.
module d_DCM (
    input  CLKIN_IN,
    input  RST_IN,
    output CLKIN_IBUFG_OUT,
    output CLK_64MHZ,
    output CLK180_64MHZ,
    output LOCKED_OUT
);
    assign CLKIN_IBUFG_OUT = CLKIN_IN;
    assign CLK_64MHZ       = CLKIN_IN;
    assign CLK180_64MHZ    = ~CLKIN_IN;
    assign LOCKED_OUT      = 1'b1;
endmodule
