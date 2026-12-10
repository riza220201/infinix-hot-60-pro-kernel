#!/usr/bin/env python3
"""Dump a .ko's exported symbols (name + modversions CRC) and its imports.

Names come from the .rela__ksymtab relocations (r_offset % 12 == 4 is the
name field of entry r_offset // 12); the relocation's symbol st_value is the
offset of the name inside __ksymtab_strings. CRCs come from __kcrctab by
entry index.
"""
import sys, struct
from elftools.elf.elffile import ELFFile


def exports(path):
    with open(path, "rb") as fh:
        f = ELFFile(fh)
        symtab = f.get_section_by_name(".symtab")
        out = []
        for tab, crctab, rel in (("__ksymtab", "__kcrctab", ".rela__ksymtab"),
                                 ("__ksymtab_gpl", "__kcrctab_gpl", ".rela__ksymtab_gpl")):
            ks = f.get_section_by_name(tab)
            if not ks:
                continue
            ks_data = ks.data()
            crc_data = f.get_section_by_name(crctab).data() if f.get_section_by_name(crctab) else b""
            strs_data = f.get_section_by_name("__ksymtab_strings").data()
            r = f.get_section_by_name(rel)
            names = {}
            if r:
                for rel_entry in r.iter_relocations():
                    off = rel_entry["r_offset"]
                    if off % 12 != 4:
                        continue
                    # R_AARCH64_PREL32 against the section symbol: the string
                    # offset within __ksymtab_strings is the addend.
                    so = rel_entry["r_addend"]
                    end = strs_data.find(b"\0", so)
                    names[off // 12] = strs_data[so:end].decode()
            n_entries = len(ks_data) // 12
            for i in range(n_entries):
                name = names.get(i, f"<entry{i}>")
                crc = struct.unpack_from("<I", crc_data, i * 4)[0] if crc_data else 0
                out.append((name, crc, tab))
        return out


def imports(path):
    with open(path, "rb") as fh:
        f = ELFFile(fh)
        v = f.get_section_by_name("__versions")
        if not v:
            return []
        data = v.data()
        out = []
        for i in range(len(data) // 64):
            crc = struct.unpack_from("<Q", data, i * 64)[0]
            name = data[i * 64 + 8:i * 64 + 64].split(b"\0")[0].decode()
            out.append((name, crc))
        return out


if __name__ == "__main__":
    p = sys.argv[1]
    mode = sys.argv[2] if len(sys.argv) > 2 else "exp"
    if mode in ("exp", "both"):
        for name, crc, tab in exports(p):
            print(f"EXPORT {name:48s} crc=0x{crc:08x} {tab}")
    if mode in ("imp", "both"):
        for name, crc in imports(p):
            print(f"IMPORT {name:48s} crc=0x{crc:08x}")
