//==========================================
// Function : Asynchronous FIFO (w/ 2 asynchronous clocks).
// Coder    : Alex Claros F.
// Date     : 15/May/2005.
// Notes    : This implementation is based on the article 
//            'Asynchronous FIFO in Virtex-II FPGAs'
//            writen by Peter Alfke. This TechXclusive 
//            article can be downloaded from the
//            Xilinx website. It has some minor modifications.
//=========================================

// `timescale 1ns / 1ps  // removed for LibreLane

`default_nettype wire
// The original async_fifo kept its full/empty direction in an SR latch ("Status", set and cleared
// combinationally from the gray pointers). LibreLane rejects latches, so this is a standard dual-clock
// FIFO with the same ports and parameters: binary + gray pointers one bit wider than the address,
// two-flop synchronisers, registered Empty_out (read clock) and Full_out (write clock), Clear_in as an
// asynchronous clear, and the same first-word-fall-through read (Data_out = Mem[read pointer]).
module async_fifo
  #(parameter    DATA_WIDTH    = 8,
                 ADDRESS_WIDTH = 4,
                 FIFO_DEPTH    = (1 << ADDRESS_WIDTH))
    (output wire [DATA_WIDTH-1:0]        Data_out,
     output reg                          Empty_out,
     input wire                          ReadEn_in,
     input wire                          RClk,
     input wire  [DATA_WIDTH-1:0]        Data_in,
     output reg                          Full_out,
     input wire                          WriteEn_in,
     input wire                          WClk,
     input wire                          Clear_in);

    reg  [DATA_WIDTH-1:0]    Mem [FIFO_DEPTH-1:0];
    reg  [ADDRESS_WIDTH:0]   wbin, wgray, rbin, rgray;        // pointers (extra MSB tells full from empty)
    reg  [ADDRESS_WIDTH:0]   rgray_w1, rgray_w2;              // read pointer synchronised to WClk
    reg  [ADDRESS_WIDTH:0]   wgray_r1, wgray_r2;              // write pointer synchronised to RClk
    wire [ADDRESS_WIDTH:0]   wbin_next  = wbin + (WriteEn_in & ~Full_out);
    wire [ADDRESS_WIDTH:0]   rbin_next  = rbin + (ReadEn_in  & ~Empty_out);
    wire [ADDRESS_WIDTH:0]   wgray_next = (wbin_next >> 1) ^ wbin_next;
    wire [ADDRESS_WIDTH:0]   rgray_next = (rbin_next >> 1) ^ rbin_next;

    assign Data_out = Mem[rbin[ADDRESS_WIDTH-1:0]];

    always @ (posedge WClk)
        if (WriteEn_in & !Full_out)
            Mem[wbin[ADDRESS_WIDTH-1:0]] <= Data_in;

    // write side
    always @ (posedge WClk or posedge Clear_in)
        if (Clear_in) begin
            wbin <= 0; wgray <= 0; rgray_w1 <= 0; rgray_w2 <= 0; Full_out <= 1'b0;
        end else begin
            wbin <= wbin_next; wgray <= wgray_next;
            rgray_w1 <= rgray; rgray_w2 <= rgray_w1;
            Full_out <= (wgray_next == {~rgray_w2[ADDRESS_WIDTH:ADDRESS_WIDTH-1], rgray_w2[ADDRESS_WIDTH-2:0]});
        end

    // read side
    always @ (posedge RClk or posedge Clear_in)
        if (Clear_in) begin
            rbin <= 0; rgray <= 0; wgray_r1 <= 0; wgray_r2 <= 0; Empty_out <= 1'b1;
        end else begin
            rbin <= rbin_next; rgray <= rgray_next;
            wgray_r1 <= wgray; wgray_r2 <= wgray_r1;
            Empty_out <= (rgray_next == wgray_r2);
        end
endmodule
