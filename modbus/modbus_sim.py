#!/usr/bin/env python3
"""
Modbus RTU/TCP register map + simulator (industrial integration layer).

The monitor exposes the same telemetry three ways: MQTT JSON (IoT),
Modbus RTU over RS-485 (PLC/SCADA), Modbus TCP (Ethernet). This module
defines the register map once and simulates both framings, including
CRC-16/MODBUS, so a PLC program (e.g. Siemens TIA Portal) can be
developed and tested against it before hardware exists.

Register map (holding registers, FC03 read; 32-bit = 2 regs, big-endian
word order, scaled integers - no float ambiguity on old PLCs):
  40001  Voltage        x100   V      uint16   (1205 = 12.05 V)
  40002  Current        x1000  A      uint16
  40003  Power          x10    W      uint16
  40004-5 Energy        x1000  kWh    uint32
  40006  Peak current   x1000  A      uint16
  40007  Status bits    bit0 overcurrent, bit1 sensor fault,
                        bit2 wifi ok, bit3 mqtt ok
  40008  Channel count  -             uint16
  40009+ per-channel blocks of 8 registers (ch1 at 40009, ch2 40017...)
         [+0 V x100][+1 I x1000][+2 P x10][+3-4 E Wh uint32]
         [+5 PF x1000][+6 THD-I x10 %][+7 status]
Coils (FC01/05): 00001 alarm reset, 00002 relay channel 1 (future)
"""
from __future__ import annotations
import json, struct

def crc16_modbus(data: bytes) -> int:
    crc = 0xFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc

class RegisterBank:
    """40001-based holding registers backed by a dict."""
    def __init__(self, channels: int = 4):
        self.regs: dict[int, int] = {}
        self.set(40008, channels)
    def set(self, addr, val): self.regs[addr] = int(val) & 0xFFFF
    def get(self, addr): return self.regs.get(addr, 0)
    def set_u32(self, addr, val):
        self.set(addr, (val >> 16) & 0xFFFF); self.set(addr + 1, val & 0xFFFF)
    def update_channel(self, ch: int, v: float, i: float, p: float,
                       e_wh: float, pf: float = 1.0, thd_pct: float = 0.0,
                       status: int = 0):
        base = 40009 + ch * 8
        self.set(base, round(v * 100)); self.set(base + 1, round(i * 1000))
        self.set(base + 2, round(p * 10)); self.set_u32(base + 3, round(e_wh))
        self.set(base + 5, round(pf * 1000)); self.set(base + 6, round(thd_pct * 10))
        self.set(base + 7, status)
        if ch == 0:  # aggregate mirrors channel totals in demo
            self.set(40001, round(v * 100)); self.set(40002, round(i * 1000))
            self.set(40003, round(p * 10)); self.set_u32(40004, round(e_wh))

def rtu_read_response(slave: int, bank: RegisterBank, start: int, count: int) -> bytes:
    """FC03 response frame: [slave][03][bytecount][data...][CRC lo][CRC hi]"""
    data = b"".join(struct.pack(">H", bank.get(start + k)) for k in range(count))
    frame = bytes([slave, 0x03, len(data)]) + data
    crc = crc16_modbus(frame)
    return frame + bytes([crc & 0xFF, crc >> 8])

def tcp_read_response(tid: int, unit: int, bank: RegisterBank,
                      start: int, count: int) -> bytes:
    """Modbus TCP: MBAP header + FC03 PDU."""
    data = b"".join(struct.pack(">H", bank.get(start + k)) for k in range(count))
    pdu = bytes([0x03, len(data)]) + data
    return struct.pack(">HHHB", tid, 0, len(pdu) + 1, unit) + pdu

if __name__ == "__main__":
    bank = RegisterBank(channels=4)
    bank.update_channel(0, 12.05, 4.583, 55.2, 1234.5, pf=0.92, thd_pct=8.4)
    bank.set(40006, 9580); bank.set(40007, 0b1100)
    rtu = rtu_read_response(1, bank, 40001, 8)
    tcp = tcp_read_response(1, 1, bank, 40001, 8)
    print(json.dumps({
        "registers_40001_40008": [bank.get(40001 + k) for k in range(8)],
        "rtu_frame_hex": rtu.hex(" "),
        "rtu_crc_valid": crc16_modbus(rtu) == 0,
        "tcp_frame_hex": tcp.hex(" "),
        "note": "simulated frames; validate against PLC in hardware phase"},
        indent=2))
