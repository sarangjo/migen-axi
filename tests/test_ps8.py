import pytest
from migen_axi.interconnect import Interface
from migen_axi.cores import ps8

rec = Interface()


@pytest.mark.parametrize(
    "rec, ps_m, res",
    [
        (rec, True, dict([
            ("o_RECARADDR", rec.ar.addr),
            ("o_RECARBURST", rec.ar.burst),
            ("o_RECARCACHE", rec.ar.cache),
            ("o_RECARID", rec.ar.id),
            ("o_RECARLEN", rec.ar.len),
            ("o_RECARLOCK", rec.ar.lock),
            ("o_RECARPROT", rec.ar.prot),
            ("o_RECARQOS", rec.ar.qos),
            ("o_RECARSIZE", rec.ar.size),
            ("o_RECARVALID", rec.ar.valid),
            ("o_RECAWADDR", rec.aw.addr),
            ("o_RECAWBURST", rec.aw.burst),
            ("o_RECAWCACHE", rec.aw.cache),
            ("o_RECAWID", rec.aw.id),
            ("o_RECAWLEN", rec.aw.len),
            ("o_RECAWLOCK", rec.aw.lock),
            ("o_RECAWPROT", rec.aw.prot),
            ("o_RECAWQOS", rec.aw.qos),
            ("o_RECAWSIZE", rec.aw.size),
            ("o_RECAWVALID", rec.aw.valid),
            ("o_RECBREADY", rec.b.ready),
            ("o_RECRREADY", rec.r.ready),
            ("o_RECWDATA", rec.w.data),
            ("o_RECWID", rec.w.id),
            ("o_RECWLAST", rec.w.last),
            ("o_RECWSTRB", rec.w.strb),
            ("o_RECWVALID", rec.w.valid),
            ("i_RECARREADY", rec.ar.ready),
            ("i_RECAWREADY", rec.aw.ready),
            ("i_RECBID", rec.b.id),
            ("i_RECBRESP", rec.b.resp),
            ("i_RECBVALID", rec.b.valid),
            ("i_RECRDATA", rec.r.data),
            ("i_RECRID", rec.r.id),
            ("i_RECRLAST", rec.r.last),
            ("i_RECRRESP", rec.r.resp),
            ("i_RECRVALID", rec.r.valid),
            ("i_RECWREADY", rec.w.ready)])),
        (rec, False, dict([
            ("i_RECARADDR", rec.ar.addr),
            ("i_RECARBURST", rec.ar.burst),
            ("i_RECARCACHE", rec.ar.cache),
            ("i_RECARID", rec.ar.id),
            ("i_RECARLEN", rec.ar.len),
            ("i_RECARLOCK", rec.ar.lock),
            ("i_RECARPROT", rec.ar.prot),
            ("i_RECARQOS", rec.ar.qos),
            ("i_RECARSIZE", rec.ar.size),
            ("i_RECARVALID", rec.ar.valid),
            ("i_RECAWADDR", rec.aw.addr),
            ("i_RECAWBURST", rec.aw.burst),
            ("i_RECAWCACHE", rec.aw.cache),
            ("i_RECAWID", rec.aw.id),
            ("i_RECAWLEN", rec.aw.len),
            ("i_RECAWLOCK", rec.aw.lock),
            ("i_RECAWPROT", rec.aw.prot),
            ("i_RECAWQOS", rec.aw.qos),
            ("i_RECAWSIZE", rec.aw.size),
            ("i_RECAWVALID", rec.aw.valid),
            ("i_RECBREADY", rec.b.ready),
            ("i_RECRREADY", rec.r.ready),
            ("i_RECWDATA", rec.w.data),
            ("i_RECWID", rec.w.id),
            ("i_RECWLAST", rec.w.last),
            ("i_RECWSTRB", rec.w.strb),
            ("i_RECWVALID", rec.w.valid),
            ("o_RECARREADY", rec.ar.ready),
            ("o_RECAWREADY", rec.aw.ready),
            ("o_RECBID", rec.b.id),
            ("o_RECBRESP", rec.b.resp),
            ("o_RECBVALID", rec.b.valid),
            ("o_RECRDATA", rec.r.data),
            ("o_RECRID", rec.r.id),
            ("o_RECRLAST", rec.r.last),
            ("o_RECRRESP", rec.r.resp),
            ("o_RECRVALID", rec.r.valid),
            ("o_RECWREADY", rec.w.ready)])),
    ])
def test_connect_interface(rec, ps_m, res):
    assert ps8.connect_interface(rec, ps_m) == res


def test_connect_m_axi_drops_wid_only():
    rec = Interface()
    result = ps8.connect_m_axi(rec)
    # PS8's AXI4 ports have no per-beat write-data ID pin ...
    assert "o_RECWID" not in result
    # ... but AWID (write *address* ID) is a real AXI4 field and must stay
    # connected. A naive "endswith('WID')" string filter would also catch
    # "RECAWID" here -- guard against that regression.
    assert "o_RECAWID" in result
    assert result["o_RECAWID"] is rec.aw.id
    assert "o_RECARID" in result
    assert set(result) == set(ps8.connect_interface(rec, True)) - {"o_RECWID"}


def test_connect_s_axi_drops_wid_only():
    rec = Interface()
    result = ps8.connect_s_axi(rec)
    assert "i_RECWID" not in result
    assert "i_RECAWID" in result
    assert result["i_RECAWID"] is rec.aw.id
    assert "i_RECARID" in result
    assert set(result) == set(ps8.connect_interface(rec, False)) - {"i_RECWID"}


def test_connect_m_axi_does_not_truncate_size():
    # unlike PS7 (AXI3, 2-bit ARSIZE/AWSIZE), PS8's ports are full AXI4 with
    # 3-bit AR/AWSIZE on every port -- no truncation should be applied.
    rec = Interface()
    assert len(ps8.connect_m_axi(rec)["o_RECAWSIZE"]) == 3
    assert len(ps8.connect_m_axi(rec)["o_RECARSIZE"]) == 3


def test_connect_s_axi_does_not_truncate_size():
    rec = Interface()
    assert len(ps8.connect_s_axi(rec)["i_RECAWSIZE"]) == 3
    assert len(ps8.connect_s_axi(rec)["i_RECARSIZE"]) == 3


def test_connect_m_axi_preserves_wide_addr():
    # PS8's own GP AXI ports are wider than the generic Interface() default
    # (e.g. 40-bit addr_width on M_AXI_HPM*_FPD/LPD) -- confirm addr width
    # passes through untouched, since ps8.py (unlike ps7.py) has no
    # truncation logic at all to interfere with it.
    rec = Interface(addr_width=40, id_width=16)
    assert len(ps8.connect_m_axi(rec)["o_RECAWADDR"]) == 40


def test_ps8_elaborates():
    # smoke test: building the Instance("PS8", ...) kwargs must not raise
    # (e.g. from a duplicate key across the merged connect_interface() dicts)
    from migen.fhdl.verilog import convert

    dut = ps8.PS8()
    convert(dut)


# The PS8 primitive's S_AXI_ACE_FPD pins (name after "SACEFPD": width), from
# Xilinx's unisim model PS8.v. Outputs are driven by the PS8, inputs by the
# PL. The port's clock is PLACECLK.
ACE_OUTPUTS = {
    "ACADDR": 44, "ACPROT": 3, "ACSNOOP": 4, "ACVALID": 1, "ARREADY": 1,
    "AWREADY": 1, "BID": 6, "BRESP": 2, "BUSER": 1, "BVALID": 1, "CDREADY": 1,
    "CRREADY": 1, "RDATA": 128, "RID": 6, "RLAST": 1, "RRESP": 4, "RUSER": 1,
    "RVALID": 1, "WREADY": 1,
}
ACE_INPUTS = {
    "ACREADY": 1, "ARADDR": 44, "ARBAR": 2, "ARBURST": 2, "ARCACHE": 4,
    "ARDOMAIN": 2, "ARID": 6, "ARLEN": 8, "ARLOCK": 1, "ARPROT": 3,
    "ARQOS": 4, "ARREGION": 4, "ARSIZE": 3, "ARSNOOP": 4, "ARUSER": 16,
    "ARVALID": 1, "AWADDR": 44, "AWBAR": 2, "AWBURST": 2, "AWCACHE": 4,
    "AWDOMAIN": 2, "AWID": 6, "AWLEN": 8, "AWLOCK": 1, "AWPROT": 3,
    "AWQOS": 4, "AWREGION": 4, "AWSIZE": 3, "AWSNOOP": 3, "AWUSER": 16,
    "AWVALID": 1, "BREADY": 1, "CDDATA": 128, "CDLAST": 1, "CDVALID": 1,
    "CRRESP": 5, "CRVALID": 1, "RACK": 1, "RREADY": 1, "WACK": 1,
    "WDATA": 128, "WLAST": 1, "WSTRB": 16, "WUSER": 1, "WVALID": 1,
}


def _ps8_ports(dut):
    from migen.fhdl.specials import Instance
    inst = next(s for s in dut.get_fragment().specials
                if isinstance(s, Instance) and s.of == "PS8")
    return {item.name: item for item in inst.items
            if isinstance(item, (Instance.Input, Instance.Output))}


def test_ps8_ace_port_pins():
    # every ACE pin, and nothing else named SACEFPD*, with the primitive's
    # width and direction
    from migen.fhdl.specials import Instance

    ports = _ps8_ports(ps8.PS8())
    expected = {"SACEFPD" + k: (w, Instance.Output)
                for k, w in ACE_OUTPUTS.items()}
    expected.update({"SACEFPD" + k: (w, Instance.Input)
                     for k, w in ACE_INPUTS.items()})
    expected["PLACECLK"] = (1, Instance.Input)
    ace_ports = {k: v for k, v in ports.items()
                 if k.startswith("SACEFPD") or k == "PLACECLK"}
    assert set(ace_ports) == set(expected)
    for name, (width, kind) in expected.items():
        assert type(ace_ports[name]) is kind, name
        assert len(ace_ports[name].expr) == width, name


def test_ps8_ace_user_master_id():
    # AxUSER = {6'b0, 4'b1111, AXI ID} (UG1085 ch. 16); the design drives only
    # the ID bits
    from migen import Module, Signal, run_simulation

    dut = ps8.PS8()
    ports = _ps8_ports(dut)
    m = Module()
    aw, ar = Signal(16), Signal(16)
    m.comb += [aw.eq(ports["SACEFPDAWUSER"].expr),
               ar.eq(ports["SACEFPDARUSER"].expr)]
    seen = {}

    def gen():
        yield dut.s_ace_fpd_user.awuser.eq(0b101010)
        yield dut.s_ace_fpd_user.aruser.eq(0b010101)
        yield
        seen["aw"] = yield aw
        seen["ar"] = yield ar

    run_simulation(m, gen())
    assert seen == {"aw": (0b1111 << 6) | 0b101010,
                    "ar": (0b1111 << 6) | 0b010101}
