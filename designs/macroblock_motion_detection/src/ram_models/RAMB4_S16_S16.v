// Behavioural model of the Xilinx RAMB4_S16_S16 block RAM (256 x 16, two ports), so the design
// synthesises without the Xilinx library. Every instance in this design drives CLKA and CLKB
// with the same clock, so both ports share one clocked block (read-before-write).
module RAMB4_S16_S16 (
    input         WEA, WEB, ENA, ENB, RSTA, RSTB, CLKA, CLKB,
    input  [7:0]  ADDRA, ADDRB,
    input  [15:0] DIA, DIB,
    output reg [15:0] DOA, DOB
);
    reg [15:0] mem [0:255];
    always @(posedge CLKA) begin
        if (ENA) begin
            if (WEA) mem[ADDRA] <= DIA;
            DOA <= RSTA ? 16'h0 : mem[ADDRA];
        end
        if (ENB) begin
            if (WEB) mem[ADDRB] <= DIB;
            DOB <= RSTB ? 16'h0 : mem[ADDRB];
        end
    end
endmodule
