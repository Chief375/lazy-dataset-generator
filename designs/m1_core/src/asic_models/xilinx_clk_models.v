// Behavioural stand-ins for the Spartan-3E clocking primitives used by the m1_core DDR controller
// (replacing the Xilinx unisim simulation models): BUFG passes through, DCM_SP outputs follow its
// input clock (phase-shifted outputs as the inverted clock) and are always locked, FDDRRSE is a DDR
// output register (D0 on C0, D1 on C1, synchronous reset/set).

module BUFG (output O, input I);
    assign O = I;
endmodule

module DCM_SP #(
    parameter real    CLKDV_DIVIDE          = 2.0,
    parameter integer CLKFX_DIVIDE          = 1,
    parameter integer CLKFX_MULTIPLY        = 4,
    parameter         CLKIN_DIVIDE_BY_2     = "FALSE",
    parameter real    CLKIN_PERIOD          = 10.0,
    parameter         CLKOUT_PHASE_SHIFT    = "NONE",
    parameter         CLK_FEEDBACK          = "1X",
    parameter         DESKEW_ADJUST         = "SYSTEM_SYNCHRONOUS",
    parameter         DFS_FREQUENCY_MODE    = "LOW",
    parameter         DLL_FREQUENCY_MODE    = "LOW",
    parameter         DUTY_CYCLE_CORRECTION = "TRUE",
    parameter [15:0]  FACTORY_JF            = 16'hC080,
    parameter integer PHASE_SHIFT           = 0,
    parameter         STARTUP_WAIT          = "FALSE"
) (
    output       CLK0, CLK90, CLK180, CLK270, CLK2X, CLK2X180, CLKDV, CLKFX, CLKFX180,
    output       LOCKED, PSDONE,
    output [7:0] STATUS,
    input        CLKFB, CLKIN, DSSEN, PSCLK, PSEN, PSINCDEC, RST
);
    assign CLK0     =  CLKIN;
    assign CLK90    =  CLKIN;
    assign CLK180   = ~CLKIN;
    assign CLK270   = ~CLKIN;
    assign CLK2X    =  CLKIN;
    assign CLK2X180 = ~CLKIN;
    assign CLKDV    =  CLKIN;
    assign CLKFX    =  CLKIN;
    assign CLKFX180 = ~CLKIN;
    assign LOCKED   = 1'b1;
    assign PSDONE   = 1'b0;
    assign STATUS   = 8'h00;
endmodule

module FDDRRSE (
    output Q,
    input  C0, C1, CE, D0, D1, R, S
);
    reg q0, q1;
    always @(posedge C0)
        if (R)       q0 <= 1'b0;
        else if (S)  q0 <= 1'b1;
        else if (CE) q0 <= D0;
    always @(posedge C1)
        if (R)       q1 <= 1'b0;
        else if (S)  q1 <= 1'b1;
        else if (CE) q1 <= D1;
    assign Q = C0 ? q0 : q1;
endmodule
