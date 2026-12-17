"""AXI Coherency Extensions (ACE).

An ACE interface is AXI4 plus:

* shareability, snoop and barrier attributes on the read and write address
  channels (``domain``, ``snoop``, ``bar``) and the AXI4 ``region``;
* a 4-bit read response, whose upper bits are IsShared and PassDirty;
* the read and write acknowledges ``rack`` and ``wack``, which the master
  pulses for one cycle after each read's last R handshake and each B
  handshake;
* three snoop channels: snoop address ``ac`` (interconnect to master), snoop
  response ``cr`` and snoop data ``cd`` (master to interconnect).

ACE-Lite is the same interface with the snoop channels unused, and ``rack`` and
``wack`` still driven.

Directions are those of the master, as in :class:`axi.Interface`. Encodings are
from the Arm AMBA AXI and ACE Protocol Specification (IHI 0022H), Part D.
"""
from enum import IntEnum, IntFlag
from migen import *  # noqa
from migen.genlib.record import set_layout_parameters
from . import axi

__all__ = ["Domain", "Bar", "ReadSnoop", "WriteSnoop", "ACSnoop", "RResp",
           "CRResp", "Interface"]


class Domain(IntEnum):
    """AxDOMAIN (Table D3-2)."""
    non_shareable = 0b00
    inner_shareable = 0b01
    outer_shareable = 0b10
    system = 0b11


class Bar(IntEnum):
    """AxBAR (Table D3-5)."""
    normal = 0b00  # normal access, respecting barriers
    memory_barrier = 0b01
    normal_ignore_barriers = 0b10
    synchronization_barrier = 0b11


class ReadSnoop(IntEnum):
    """ARSNOOP (Table D3-7). 0b0000 is ReadNoSnoop in the Non-shareable and
    System domains, ReadOnce in the Inner and Outer Shareable domains, and a
    barrier when ARBAR[0] is set."""
    read_once = 0b0000
    read_no_snoop = 0b0000
    read_shared = 0b0001
    read_clean = 0b0010
    read_not_shared_dirty = 0b0011
    read_unique = 0b0111
    clean_shared = 0b1000
    clean_invalid = 0b1001
    clean_unique = 0b1011
    make_unique = 0b1100
    make_invalid = 0b1101
    dvm_complete = 0b1110
    dvm_message = 0b1111


class WriteSnoop(IntEnum):
    """AWSNOOP (Table D3-8). 0b000 is WriteNoSnoop in the Non-shareable and
    System domains, WriteUnique in the Inner and Outer Shareable domains, and a
    barrier when AWBAR[0] is set."""
    write_unique = 0b000
    write_no_snoop = 0b000
    write_line_unique = 0b001
    write_clean = 0b010
    write_back = 0b011
    evict = 0b100
    write_evict = 0b101


class ACSnoop(IntEnum):
    """ACSNOOP (Table D3-19): the only eight snoop types a cached master can
    receive, plus the two DVM types."""
    read_once = 0b0000
    read_shared = 0b0001
    read_clean = 0b0010
    read_not_shared_dirty = 0b0011
    read_unique = 0b0111
    clean_shared = 0b1000
    clean_invalid = 0b1001
    make_invalid = 0b1101
    dvm_complete = 0b1110
    dvm_message = 0b1111


class RResp(IntFlag):
    """RRESP[3:2] (Table D3-14). RRESP[1:0] is the AXI response
    (:class:`axi.Response`)."""
    pass_dirty = 0b0100
    is_shared = 0b1000


class CRResp(IntFlag):
    """CRRESP[4:0] (Table D3-21). PassDirty without DataTransfer is illegal, and
    so is IsShared in reply to ReadUnique, CleanInvalid or MakeInvalid
    (Table D3-22)."""
    data_transfer = 0b00001
    error = 0b00010
    pass_dirty = 0b00100
    is_shared = 0b01000
    was_unique = 0b10000


def _ace_layout():
    extra = {
        "aw": [
            ("domain", 2, DIR_M_TO_S),  # shareability domain
            ("snoop", 3, DIR_M_TO_S),  # write transaction type
            ("bar", 2, DIR_M_TO_S),  # barrier type
            ("region", 4, DIR_M_TO_S),  # region identifier
        ],
        "ar": [
            ("domain", 2, DIR_M_TO_S),
            ("snoop", 4, DIR_M_TO_S),  # read transaction type
            ("bar", 2, DIR_M_TO_S),
            ("region", 4, DIR_M_TO_S),
        ],
    }
    # AXI4 has a 1-bit AxLOCK (the 2-bit field in axi._layout is AXI3's), and
    # ACE widens RRESP to 4 bits
    widths = {("aw", "lock"): 1, ("ar", "lock"): 1, ("r", "resp"): 4}
    layout = []
    for channel, fields in axi._layout:
        fields = [(name, widths.get((channel, name), width), direction)
                  for name, width, direction in fields]
        # keep valid and ready last, as in the other channels
        handshake = [f for f in fields if f[0] in ("valid", "ready")]
        fields = [f for f in fields if f[0] not in ("valid", "ready")]
        layout.append((channel, fields + extra.get(channel, []) + handshake))
    layout += [
        ("rack", 1, DIR_M_TO_S),  # read acknowledge
        ("wack", 1, DIR_M_TO_S),  # write acknowledge
        # snoop address channel
        ("ac", [
            ("addr", "addr_width", DIR_S_TO_M),
            ("snoop", 4, DIR_S_TO_M),  # snoop transaction type
            ("prot", 3, DIR_S_TO_M),
            ("valid", 1, DIR_S_TO_M),
            ("ready", 1, DIR_M_TO_S),
        ]),
        # snoop response channel
        ("cr", [
            ("resp", 5, DIR_M_TO_S),
            ("valid", 1, DIR_M_TO_S),
            ("ready", 1, DIR_S_TO_M),
        ]),
        # snoop data channel
        ("cd", [
            ("data", "cd_width", DIR_M_TO_S),
            ("last", 1, DIR_M_TO_S),
            ("valid", 1, DIR_M_TO_S),
            ("ready", 1, DIR_S_TO_M),
        ]),
    ]
    return layout


_layout = _ace_layout()


class Interface(axi.Interface):
    """An ACE interface. ``cd_width`` is the snoop data width, by default the
    same as ``data_width``."""
    def __init__(self, data_width=32, addr_width=32, id_width=12,
                 cd_width=None, name=None):
        self.addr_width = addr_width
        self.data_width = data_width
        self.id_width = id_width
        self.cd_width = data_width if cd_width is None else cd_width
        Record.__init__(
            self,
            set_layout_parameters(
                _layout, data_width=data_width, addr_width=addr_width,
                wstrb_width=data_width // 8, id_width=id_width,
                cd_width=self.cd_width),
            name=name)

    @staticmethod
    def like(other, name=None):
        return Interface(
            data_width=other.data_width, addr_width=other.addr_width,
            id_width=other.id_width,
            cd_width=getattr(other, "cd_width", None), name=name)
