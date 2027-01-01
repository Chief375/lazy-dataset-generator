/*
`default_nettype wire
 * ptp_queue.v
 * 
 * Copyright (c) 2012, BABY&HW. All rights reserved.
 *
 * This library is free software, you can redistribute it and/or
 * modify it under the terms of the GNU Lesser General Public
 * License as published by the Free Software Foundation, either
 * version 2.1 of the License, or (at your option) any later version.
 *
 * This library is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY, without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU
 * Lesser General Public License for more details.
 *
 * You should have received a copy of the GNU Lesser General Public
 * License along with this library, if not, write to the Free Software
 * Foundation, Inc., 51 Franklin Street, Fifth Floor, Boston,
 * MA 02110-1301  USA
 */

// `timescale 1ns/1ns  // removed for LibreLane
// `include "define.h"  // only picks USE_XILINX_IP or USE_ALTERA_IP (lives in par/); without it the generic FIFO below is used

module ptp_queue (
  input          aclr,
  input	 [127:0] data,
  input	         rdclk,
  input	         rdreq,
  input	         wrclk,
  input	         wrreq,
  output [127:0] q,
  output         rdempty,
  output [  3:0] rdusedw,
  output         wrfull,
  output [  3:0] wrusedw
);

`ifdef USE_ALTERA_IP
dcfifo_128b_16 dcfifo(
  .aclr(aclr),

  .wrclk(wrclk),
  .wrreq(wrreq),
  .data(data),
  .wrfull(wrfull),
  .wrusedw(wrusedw),

  .rdclk(rdclk),
  .rdreq(rdreq),
  .q(q),
  .rdempty(rdempty),
  .rdusedw(rdusedw)
);
`endif

`ifdef USE_XILINX_IP
dcfifo_128b_16 dcfifo(
  .rst(aclr),

  .wr_clk(wrclk),
  .wr_en(wrreq),
  .din(data),
  .full(wrfull),
  .wr_data_count(wrusedw),

  .rd_clk(rdclk),
  .rd_en(rdreq),
  .dout(q),
  .empty(rdempty),
  .rd_data_count(rdusedw)
);
`endif

`ifndef USE_ALTERA_IP
`ifndef USE_XILINX_IP
// Generic dual-clock FIFO (16 x 128, gray-coded pointers) for when no vendor FIFO IP is used
reg  [127:0] mem [0:15];
reg  [4:0] wptr_bin, wptr_gray, rptr_bin, rptr_gray;
reg  [4:0] rptr_gray_w1, rptr_gray_w2, wptr_gray_r1, wptr_gray_r2;
reg  [127:0] q_r;

function [4:0] gray2bin(input [4:0] g);
  integer i;
  begin
    gray2bin[4] = g[4];
    for (i = 3; i >= 0; i = i - 1) gray2bin[i] = gray2bin[i+1] ^ g[i];
  end
endfunction

wire [4:0] rptr_bin_w = gray2bin(rptr_gray_w2);
wire [4:0] wptr_bin_r = gray2bin(wptr_gray_r2);
wire       full_w  = (wptr_gray == {~rptr_gray_w2[4:3], rptr_gray_w2[2:0]});
wire       empty_r = (rptr_gray == wptr_gray_r2);
wire [4:0] wnext = wptr_bin + 5'd1;
wire [4:0] rnext = rptr_bin + 5'd1;

always @(posedge wrclk or posedge aclr)
  if (aclr) begin
    wptr_bin <= 0; wptr_gray <= 0; rptr_gray_w1 <= 0; rptr_gray_w2 <= 0;
  end else begin
    rptr_gray_w1 <= rptr_gray; rptr_gray_w2 <= rptr_gray_w1;
    if (wrreq && !full_w) begin
      wptr_bin <= wnext; wptr_gray <= wnext ^ (wnext >> 1);
    end
  end

always @(posedge wrclk)
  if (wrreq && !full_w) mem[wptr_bin[3:0]] <= data;

always @(posedge rdclk or posedge aclr)
  if (aclr) begin
    rptr_bin <= 0; rptr_gray <= 0; wptr_gray_r1 <= 0; wptr_gray_r2 <= 0; q_r <= 0;
  end else begin
    wptr_gray_r1 <= wptr_gray; wptr_gray_r2 <= wptr_gray_r1;
    if (rdreq && !empty_r) begin
      q_r <= mem[rptr_bin[3:0]];
      rptr_bin <= rnext; rptr_gray <= rnext ^ (rnext >> 1);
    end
  end

assign q       = q_r;
assign rdempty = empty_r;
assign wrfull  = full_w;
assign wrusedw = wptr_bin[3:0] - rptr_bin_w[3:0];
assign rdusedw = wptr_bin_r[3:0] - rptr_bin[3:0];
`endif
`endif

endmodule
