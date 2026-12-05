"""Compile the Windows SDF pixel shader and its GameMaker binding metadata."""
from __future__ import annotations

import ctypes
import os
import struct
from pathlib import Path


def compile_outline(source: Path) -> bytes:
    if os.name != "nt":
        raise ValueError("Building the Windows outline shader requires Windows d3dcompiler_47.dll")
    compiler = ctypes.WinDLL("d3dcompiler_47.dll")
    compile_shader = compiler.D3DCompile
    compile_shader.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_char_p,
                              ctypes.c_void_p, ctypes.c_void_p, ctypes.c_char_p,
                              ctypes.c_char_p, ctypes.c_uint, ctypes.c_uint,
                              ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_void_p)]
    compile_shader.restype = ctypes.c_long
    code, errors = ctypes.c_void_p(), ctypes.c_void_p()
    content = source.read_bytes()
    result = compile_shader(content, len(content), str(source).encode(), None, None,
                            b"main", b"ps_4_0", 1 << 15, 0,
                            ctypes.byref(code), ctypes.byref(errors))

    def blob(pointer: ctypes.c_void_p) -> bytes:
        vtable = ctypes.cast(pointer, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        address = ctypes.WINFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p)(vtable[3])(pointer)
        size = ctypes.WINFUNCTYPE(ctypes.c_size_t, ctypes.c_void_p)(vtable[4])(pointer)
        return ctypes.string_at(address, size)

    def release(pointer: ctypes.c_void_p) -> None:
        if pointer:
            vtable = ctypes.cast(pointer, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
            ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtable[2])(pointer)

    try:
        if result < 0:
            raise ValueError("Outline shader compilation failed: "
                             + (blob(errors).decode(errors="replace") if errors else str(result)))
        return wrap_pixel_shader(blob(code))
    finally:
        release(code)
        release(errors)


def wrap_pixel_shader(bytecode: bytes) -> bytes:
    # GM HLSL11 v1 header: counts, bytecode size, then offsets to cbuffer,
    # uniform, sampler, texture, input and bytecode tables. All offsets are
    # relative to this blob. Layout is fixed to outline.hlsl, not arbitrary HLSL.
    if bytecode[:4] != b"DXBC":
        raise ValueError("Expected DXBC pixel shader")
    header_size = 52
    buffer_offset = header_size
    uniform_offset = buffer_offset + 20
    sampler_offset = uniform_offset + 3 * 32
    texture_offset = sampler_offset + 12
    input_offset = texture_offset + 12
    code_offset = input_offset + 2 * 20
    names = bytearray()

    def name(value: str) -> int:
        offset = code_offset + len(bytecode) + len(names)
        names.extend(value.encode("ascii") + b"\0")
        return offset

    header = struct.pack("<13I", 1, 1, 3, 1, 1, 2, len(bytecode), buffer_offset,
                         uniform_offset, sampler_offset, texture_offset, input_offset, code_offset)
    buffers = struct.pack("<5I", name("$Globals"), 0, 1, 3, 48)
    uniforms = b"".join(struct.pack("<8I", name(value), 0, i * 16, 16, 5, 4, 1, 0)
                        for i, value in enumerate(("_bf_core", "_bf_border", "_bf_distance")))
    samplers = struct.pack("<3I", name("sampler__gm_BaseTexture"), 0, 1)
    textures = struct.pack("<3I", name("texture__gm_BaseTexture"), 0, 1)
    inputs = (struct.pack("<5I", name("TEXCOORD"), 0, 0, 5, 15)
              + struct.pack("<5I", name("TEXCOORD"), 1, 1, 5, 3))
    return header + buffers + uniforms + samplers + textures + inputs + bytecode + names
