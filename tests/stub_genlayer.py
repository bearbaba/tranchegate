"""Minimal local stub of the genlayer module for unit tests.

Simulates sender/value/datetime, TreeMap storage, nondet prompt
responses (queue-driven) and GEN transfers (recorded, not moved).
"""
import sys
import types
from datetime import datetime, timezone


class UserError(Exception):
    pass


class Return:
    def __init__(self, calldata):
        self.calldata = calldata


class Address:
    def __init__(self, value):
        text = str(value).strip().lower()
        if not text.startswith("0x") or len(text) != 42:
            raise ValueError("bad address")
        int(text[2:], 16)
        self.as_hex = text


def u256(value):
    return int(value)


class TreeMap(dict):
    pass


class _Message:
    def __init__(self):
        self.sender_address = Address("0x" + "1" * 40)
        self.value = 0


class _VM:
    UserError = UserError
    Return = Return

    @staticmethod
    def run_nondet_unsafe(leader_fn, validator_fn):
        candidate = leader_fn()
        if not validator_fn(Return(candidate)):
            raise UserError("validator disagreement")
        return candidate


class _Nondet:
    responses = []

    @classmethod
    def exec_prompt(cls, prompt, response_format=None):
        if not cls.responses:
            raise AssertionError("no stubbed nondet response queued")
        return cls.responses.pop(0)


class _Write:
    def __call__(self, fn):
        return fn

    @staticmethod
    def payable(fn):
        return fn


class _Public:
    write = _Write()

    @staticmethod
    def view(fn):
        return fn


class _Evm:
    @staticmethod
    def contract_interface(cls):
        class _Proxy:
            transfers = []

            def __init__(self, recipient):
                self.recipient = recipient

            def emit_transfer(self, value=0):
                _Proxy.transfers.append(
                    (self.recipient.as_hex, int(value)))

        return _Proxy


class Contract:
    pass


def install():
    mod = types.ModuleType("genlayer")
    gl = types.SimpleNamespace()
    gl.Contract = Contract
    gl.public = _Public
    gl.vm = _VM
    gl.nondet = _Nondet
    gl.evm = _Evm
    gl.message = _Message()
    gl.message_raw = {}
    mod.gl = gl
    mod.Address = Address
    mod.u256 = u256
    mod.TreeMap = TreeMap
    mod.__all__ = ["gl", "Address", "u256", "TreeMap"]
    sys.modules["genlayer"] = mod
    return gl


def set_sender(gl, address, value=0, now=None):
    gl.message.sender_address = Address(address)
    gl.message.value = int(value)
    if now is not None:
        gl.message_raw = {
            "datetime": datetime.fromtimestamp(
                now, tz=timezone.utc).isoformat()}


def queue_verdicts(gl, *candidates):
    """Queue leader+validator responses (each adjudication pops two)."""
    gl.nondet.responses = []
    for cand in candidates:
        gl.nondet.responses.append(dict(cand))
        gl.nondet.responses.append(dict(cand))
