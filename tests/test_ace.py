from migen.genlib.record import DIR_M_TO_S, DIR_S_TO_M
from migen_axi.interconnect import axi, ace


def flat_layout(layout, prefix=()):
    """{(channel, field) or (field,): (width, direction)}"""
    fields = {}
    for name, shape, *rest in layout:
        if isinstance(shape, list):
            fields.update(flat_layout(shape, prefix + (name,)))
        else:
            fields[prefix + (name,)] = (shape, rest[0])
    return fields


def test_is_axi_interface():
    assert isinstance(ace.Interface(name="ace"), axi.Interface)


def test_extends_axi4():
    # every AXI4 field is there, in the same direction; only AxLOCK (AXI4's
    # 1 bit, not AXI3's 2) and RRESP (IsShared and PassDirty) change width
    axi4 = flat_layout(axi.Interface(data_width=128, addr_width=44,
                                     id_width=6).layout)
    rec = flat_layout(ace.Interface(data_width=128, addr_width=44,
                                    id_width=6).layout)
    changed = {("aw", "lock"): 1, ("ar", "lock"): 1, ("r", "resp"): 4}
    for key, (width, direction) in axi4.items():
        assert key in rec, key
        assert rec[key] == (changed.get(key, width), direction), key


def test_ace_fields():
    rec = flat_layout(ace.Interface(data_width=128, addr_width=44,
                                    id_width=6).layout)
    expected = {
        ("aw", "domain"): (2, DIR_M_TO_S),
        ("aw", "snoop"): (3, DIR_M_TO_S),
        ("aw", "bar"): (2, DIR_M_TO_S),
        ("aw", "region"): (4, DIR_M_TO_S),
        ("ar", "domain"): (2, DIR_M_TO_S),
        ("ar", "snoop"): (4, DIR_M_TO_S),
        ("ar", "bar"): (2, DIR_M_TO_S),
        ("ar", "region"): (4, DIR_M_TO_S),
        ("rack",): (1, DIR_M_TO_S),
        ("wack",): (1, DIR_M_TO_S),
        ("ac", "addr"): (44, DIR_S_TO_M),
        ("ac", "snoop"): (4, DIR_S_TO_M),
        ("ac", "prot"): (3, DIR_S_TO_M),
        ("ac", "valid"): (1, DIR_S_TO_M),
        ("ac", "ready"): (1, DIR_M_TO_S),
        ("cr", "resp"): (5, DIR_M_TO_S),
        ("cr", "valid"): (1, DIR_M_TO_S),
        ("cr", "ready"): (1, DIR_S_TO_M),
        ("cd", "data"): (128, DIR_M_TO_S),
        ("cd", "last"): (1, DIR_M_TO_S),
        ("cd", "valid"): (1, DIR_M_TO_S),
        ("cd", "ready"): (1, DIR_S_TO_M),
    }
    for key, value in expected.items():
        assert rec.get(key) == value, key


def test_cd_width():
    assert len(ace.Interface(data_width=128).cd.data) == 128
    assert len(ace.Interface(data_width=128, cd_width=64).cd.data) == 64


def test_like():
    a = ace.Interface(data_width=128, addr_width=44, id_width=6, cd_width=64)
    b = ace.Interface.like(a)
    assert isinstance(b, ace.Interface)
    assert (b.data_width, b.addr_width, b.id_width, b.cd_width) == \
        (128, 44, 6, 64)


def test_snoop_encodings_agree():
    # a snoop type keeps the encoding of the read transaction of the same name
    # (IHI 0022H Tables D3-7 and D3-19)
    for snoop in ace.ACSnoop:
        assert ace.ReadSnoop[snoop.name] == snoop, snoop.name


def test_noncoherent_aliases():
    # without a shareable domain, the coherent encodings 0 mean "no snoop"
    assert ace.ReadSnoop.read_no_snoop is ace.ReadSnoop.read_once
    assert ace.WriteSnoop.write_no_snoop is ace.WriteSnoop.write_unique
