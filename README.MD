# Game Boy Emulator

A small, original Nintendo Game Boy emulator written in Python. The project is built as a hands-on exploration of the Game Boy's hardware: it loads cartridge ROMs, executes LR35902 instructions, advances the timer and LCD in step with the CPU, and presents the resulting 160 x 144 image through Pygame.

> This is a personal learning project(AI was only used for formatting and summerization*this*) and is still under development. The current launcher is configured to load `dm.gb` directly from the project directory.

## Features

- LR35902 / SM83-compatible 8-bit CPU core
- 8-bit registers and 16-bit register-pair operations
- Primary opcode and CB-prefixed opcode tables
- Arithmetic, logical, rotate, shift, bit-test, reset, and set instructions
- Conditional and unconditional jumps, calls, returns, restarts, stack operations, and interrupt control
- 64 KiB CPU address space with cartridge ROM/RAM banking support for several MBC types
- Timer and divider registers
- Interrupt request and dispatch handling
- Scanline-based LCD timing and background/window/sprite rendering
- Pygame output scaled to a 640 x 576 window

## Requirements

- Python 3
- [Pygame](https://www.pygame.org/)
- [NumPy](https://numpy.org/)

Install the Python dependencies with:

```bash
python -m pip install pygame numpy
```

## Running

From the project directory, run:

```bash
python GB.py
```

The program initializes the CPU, loads `dm.gb`, reads the cartridge header, and repeatedly executes one frame at a time at a target of 60 FPS. To try another ROM, change the argument in the `load_rom` call near the bottom of `GB.py`:

```python
gb.load_rom("tetris.gb")
```

The ROM files included in this repository are useful for experimentation. Please only use cartridge images that you are legally allowed to use.

## Processor implementation

The processor is implemented by the `cpu` class in [`GB.py`](GB.py). It models the Game Boy's Sharp LR35902 processor, commonly described as an SM83-derived 8-bit CPU running at approximately 4.194304 MHz.

### Registers and flags

The core stores the eight 8-bit registers individually:

```text
A  F    B  C    D  E    H  L
```

The `F` register contains the four Game Boy condition flags in its upper nibble:

| Flag | Meaning |
| --- | --- |
| Z | The result was zero |
| N | The previous operation was a subtraction |
| H | Half-carry or half-borrow occurred at bit 3 |
| C | Carry or borrow occurred at bit 7 |

The lower nibble of `F` is kept clear, matching the hardware. Helper methods combine and split the register pairs `AF`, `BC`, `DE`, and `HL`. The core also tracks the 16-bit program counter (`PC`) and stack pointer (`SP`).

### Opcode tables

Each instruction is represented by an `Opcode` object containing:

- the opcode byte
- a readable mnemonic
- instruction length
- cycle count
- a list of execution steps

The normal instruction set is stored in `opcode_table`. Instructions beginning with `0xCB` use the second byte to select an entry from `cb_opcode_table`, which contains the rotate/shift, `BIT`, `RES`, and `SET` families.

This table-driven design keeps instruction decoding separate from the individual operation helpers. The initialization routine explicitly maps the instruction families, including load/store, arithmetic, control flow, stack, interrupt, and bit manipulation instructions.

### Cycle-stepped execution

Execution is split into small steps rather than completing an entire instruction in one call. `execute_cycle()` performs the following loop:

1. Fetch the opcode at `PC` when no instruction is currently active.
2. Advance `PC` and decode CB-prefixed instructions when necessary.
3. Execute the current instruction's next step.
4. Advance the timing counter by four T-cycles.
5. Clear the active instruction when all of its steps have completed.

The frame loop runs until `t_cycle` reaches `70,224`, the number of CPU T-cycles in a DMG frame. Timer updates and LCD/graphics updates are called alongside CPU execution so peripherals progress with the processor instead of only after a frame has finished.

### Instruction behavior

Instruction helpers implement the CPU's 8-bit and 16-bit behavior, including masking results to the appropriate width and updating flags according to the operation. The implemented families include:

- data movement: `LD`, high-memory loads, immediate loads, and auto-increment/decrement through `(HL)`
- arithmetic and comparison: `ADD`, `ADC`, `SUB`, `SBC`, `INC`, `DEC`, and `CP`
- logical operations: `AND`, `OR`, `XOR`, `CPL`, and `DAA`
- rotations and shifts: `RLCA`, `RLA`, `RRCA`, `RRA`, plus CB-prefixed bit operations
- control flow: `JP`, `JR`, `CALL`, `RET`, conditional branches, and `RST`
- processor state: `DI`, `EI`, `HALT`, `STOP`, and `RETI`
- stack and register-pair operations: `PUSH`, `POP`, 16-bit loads, additions, increments, and decrements

### Interrupts and CPU state

The core tracks the interrupt master enable state (`IME`), halt/stop state, and delayed interrupt enabling from `EI`. Interrupt requests are represented through the Game Boy interrupt flag and interrupt-enable registers. When an enabled interrupt is accepted, the CPU pushes its current `PC` and jumps to the corresponding vector, such as `0x0040` for V-Blank or `0x0050` for the timer interrupt.

## Hardware emulation around the CPU

The CPU shares a 16-bit memory interface with the rest of the emulator. `read_memory()` and `write_memory()` route accesses to normal memory, cartridge ROM banks, cartridge RAM, and memory-mapped hardware registers. The cartridge header is used to identify the memory bank controller and available RAM.

The timer implementation advances the divider and programmable timer registers from CPU timing. The LCD implementation advances the current scanline, updates LCD modes, requests V-Blank/LCD interrupts, and renders background, window, and sprite data into the emulator's screen buffer. At the end of each frame, that buffer is converted to a NumPy surface and displayed through Pygame.

## Project layout

```text
GB.py       Emulator, CPU, memory, timing, LCD, and renderer
*.gb        Game Boy ROM images used for testing
2.txt       Diagnostic comparison log used by the emulator's test helpers
```

## Future improvements

Some natural next steps for the project are:

- accept a ROM path from the command line instead of hardcoding `dm.gb`
- add keyboard input and joypad register emulation
- isolate the CPU, memory, timer, PPU, and frontend into separate modules
- add automated CPU and timing tests
- improve compatibility with additional cartridge controllers and ROMs
- add audio emulation and save-file support

## License

No license has been selected for this project yet. Until one is added, please treat the source as all rights reserved and ask before redistributing it.
