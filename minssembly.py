#!/usr/bin/env python3

import subprocess
import os
import sys

LINKER_SCRIPT = """
OUTPUT_ARCH(riscv)
ENTRY(_start)

MEMORY
{
    RAM (rwx) : ORIGIN = 0x00000000, LENGTH = 0x00001000
}

SECTIONS
{
    .text : {
        *(.text.startup)
        *(.text .text.*)
    } > RAM

    .rodata : ALIGN(4) {
        *(.rodata .rodata.*)
        *(.srodata .srodata.*)
    } > RAM

    .data : ALIGN(4) {
        *(.data .data.*)
        *(.sdata .sdata.*)
    } > RAM

    .bss : ALIGN(4) {
        __bss_start = .;
        *(.bss .bss.*)
        *(.sbss .sbss.*)
        *(COMMON)
        __bss_end = .;
    } > RAM

    __stack_top = ORIGIN(RAM) + LENGTH(RAM);
}
"""

CRT0_ASM = """
.section .text.startup, "ax"
.globl _start

_start:
    /* Set stack pointer to top of RAM */
    lui sp, %hi(__stack_top)
    addi sp, sp, %lo(__stack_top)

    /* Zero .bss */
    lui t0, %hi(__bss_start)
    addi t0, t0, %lo(__bss_start)
    lui t1, %hi(__bss_end)
    addi t1, t1, %lo(__bss_end)

bss_loop:
    bgeu t0, t1, bss_done
    sw zero, 0(t0)
    addi t0, t0, 4
    j bss_loop

bss_done:
    /* Call main */
    call main

    /* Halt: ecall traps the CPU tick (our SYSTEM handler ends on it) */
    ecall

    /* Fallback infinite loop */
1:  j 1b
"""


def generate_binary_bits(c_filename, output_txt_filename):
    # Define names for intermediate files
    obj_filename = "temp_main.o"
    bin_filename = "temp_instructions.bin"
    
    # Write crt0.S and link.ld to temp files
    with open("temp_crt0.S", "w") as f:
        f.write(CRT0_ASM)
    with open("temp_link.ld", "w") as f:
        f.write(LINKER_SCRIPT)

    try:
        print(f"Compiling {c_filename}...")
        print(f"Compiling {c_filename} for RISC-V 32 with Clang...")
        # Compile C to object (RICV32I)
        subprocess.run(
            [
                "clang",
                "--target=riscv32-unknown-elf",
                "-march=rv32i",
                "-mabi=ilp32",
                "-nostdlib",
                "-O1",
                "-fno-pic",
                "-mno-relax",
                "-c", c_filename,
                "-o", "temp_main.o"
            ],
            check=True
        )
        
         # Compile crt0.S to object
        subprocess.run(
            [
                "clang",
                "--target=riscv32-unknown-elf",
                "-march=rv32i",
                "-mabi=ilp32",
                "-fno-pic",
                "-mno-relax",
                "-c", "temp_crt0.S",
                "-o", "temp_crt0.o"
            ], 
            check=True
        )

        print("Linking...")
        subprocess.run(
            [
                "ld.lld",
                "-T", "temp_link.ld",
                "temp_crt0.o",
                "temp_main.o",
                "-o", "temp_elf"
            ],
            check=True
        )

        print("Extracting raw instruction bytes...")
        # Step 2: Use llvm-objcopy to strip only the .text section
        subprocess.run(
            [
                "llvm-objcopy",
                "-O", "binary",
                "temp_elf",
                bin_filename
            ], 
            check=True
        )
        
        print(f"Converting bytes to human-readable bits string...")
        # 2. Read the raw binary file bytes
        with open(bin_filename, "rb") as f:
            bytes_data = f.read()
        
        ram_cells = int(os.environ.get("RAM_CELLS", "16"))
        max_bytes = ram_cells * 256
        if len(bytes_data) > max_bytes:
            print(f"ERROR: binary is {len(bytes_data)} bytes, "
                  f"but RAM only holds {max_bytes} bytes ({ram_cells} cells)")
            sys.exit(1)

        print(f"Binary size: {len(bytes_data)} bytes ({len(bytes_data)//4} instructions)")

        # 3. Process every 4 bytes (32-bit chunk) into a text string of 0s and 1s
        bit_lines = []
        bit_lines.append("set cell_index 0")
        bit_lines.append("set slot_index 0")
        bit_lines.append("getlink ram 0")
        for i in range(0, len(bytes_data), 4):
            chunk = bytes_data[i:i+4]
            if len(chunk) == 4:
                decimal_val = int.from_bytes(chunk, "little")
                bit_lines.append(f"write {decimal_val} ram slot_index")
                bit_lines.append("op add slot_index slot_index 1")
                jump_line_index = len(bit_lines)
                select_line_index = jump_line_index + 2
                bit_lines.append(f"jump {select_line_index} lessThan slot_index 64")
                bit_lines.append("op add cell_index cell_index 1")
                bit_lines.append("select slot_index greaterThan slot_index 63 0 slot_index")
                bit_lines.append("getlink ram cell_index")
        # Sentinel, so that the cpu doesn't read data/random values as instructions at the boundary.
        bit_lines.append("write 0 ram slot_index")
        bit_lines.append("stop")
        
        # 4. Write pure, clean lines directly to your final text file
        with open(output_txt_filename, "w") as f:
            f.write("\n".join(bit_lines) + "\n")

        print(f"Success! Clean bit streams saved to: {output_txt_filename}")

    except subprocess.CalledProcessError as e:
            print(f"Error during compilarion or extraction: {e}")

    finally:
        # Clean up the messy temporary files automatically
        for temp_file in [obj_filename, bin_filename, "temp_crt0.S",
                          "temp_link.ld", "temp_crt0.o", "temp_elf"]:
            if os.path.exists(temp_file):
                os.remove(temp_file)
        
# Run the process
if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Correct use: ./minssembly <C_codefile> <output file name>")
        sys.exit(1)
    
    #Capture the direct names for the command line arguments
    input_file = sys.argv[1]
    output_file = sys.argv[2]

    generate_binary_bits(input_file, output_file)
