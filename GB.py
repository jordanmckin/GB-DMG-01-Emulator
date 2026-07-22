import time
import pygame
import numpy as np


#Sharp SM83Sharp SM83 LR35902 8-bit  4.194304 MHz

#================ CONSTANTS ======================

pygame.init()
SCALE = 4
SCREEN_WIDTH = 160 * SCALE
SCREEN_HEIGHT = 144 * SCALE
screen = pygame.display.set_mode((SCREEN_WIDTH,SCREEN_HEIGHT))
pygame.display.set_caption("GAMEBOY DMC SCREEN")


#FLAGS - A REG
z_FLAG = "z" #Set to 1 when the result of an operation is 0; otherwise reset
n_FLAG = "n" #Set to 1 following execution of the substruction instruction, regardless of the result.
h_FLAG = "h" #Set to 1 when an operation results in carrying from or borrowing to bit 3
c_FLAG = "c" #Set to 1 when an operation results in carrying from or borrowing to bit 7

#8BIT REGS
a_REG="a"
b_REG="b"
c_REG="c"
d_REG="d"
e_REG="e"
f_REG="f"
l_REG="l"
h_REG="h"

#TIMER
TIMER_DIVIDER_REG = 0xFF04 
TIMER_COUNTER_ADDRESS = 0xFF05
TIMER_MODULO = 0xff06
TIMER_CONTROL = 0xff07
DIVIDER_REGISTER = 0xFF04


#LCD
LCD_CONTROL = 0xFF40
CUR_SCANLINE = 0xFF44
LCD_STATUS = 0xFF41 #UPPER BITS ARE INTERUPTS, LOWER BITS ARE THE 4 MODES

H_BLANK = 0
V_BLANK = 1
SPRITE_SEARCH = 2
TRANSFER_DATA_LCD_DRIVER = 3

MODE_0_INTERUPT_BIT = 3
MODE_1_INTERUPT_BIT = 4
MODE_2_INTERUPT_BIT = 5

#GRAPHICS
SCROLL_Y = 0xFF42
SCROLL_X = 0xFF43
WINDOW_Y = 0xFF4A
WINDOW_X = 0xFF4B

#INTERUPT
INTERUPT_FLAG_ADDRESS = 0xFF0F
INTERUPT_ENABLED_ADDRESS = 0xFFFF
V_BLANK_INTERUPT_ADDRESS = 0x40
LCD_INTERUPT_ADDRESS = 0x48
TIMER_INTERUPT_ADDRESS = 0x50
SERIAL_LINK_INTERUPT_ADDRESS = 0x58
JOYPAD_INTERUPT_ADDRESS = 0x60
V_BLANK_BIT = 0
LCD_BIT = 1
TIMER_BIT = 2
SERIAL_LINK_BIT = 3
JOYPAD_BIT = 4




#LD OPCODE VALS
LD_REGISTERS = {
    0: "b",
    1: "c",
    2: "d",
    3: "e",
    4: "h",
    5: "l",
    6: "hl",
    7: "a"
}



#================ CONSTANTS ======================

class Opcode:
    def __init__(self, code, name, length, cycles, steps=None):
        self.code = code
        self.name = name
        self.length = length
        self.cycles = cycles
        self.steps = steps

class cpu:

    #8 bit registers
    registers = {
    "a": 0, "f": 0,
    "b": 0, "c": 0,
    "d": 0, "e": 0,
    "h": 0, "l": 0
    } 
    #16 bit registers
    program_counter = 0
    stack_pointer = 0 #16 bit

    #Machine & Tick 
    m_cycle = 0
    t_cycle = 0 
    max_t_cycle = 70224
    TIMER_COUNTER = 1024 #default calculated value DMG
    DIV_TIMER_COUNTER = 0
    M_TIMER_VAR = 0
    SCANLINE_COUNTER = 456
    #OPCODE
    current_Opcode = Opcode(0x00, "NOP", 1, 1)
    step_index = 0
    opcode_table = {}
    cb_opcode_table = {}
    CB_CODE = False

    #Interupt Flag ~ system only var
    IME = True
    HALT_MODE = False
    STOP_MODE = False
    re_enable_ime_callback = False
    re_enable_ime_exeuction_wait = 0


    #LCD SCREEN
    Screen_Data = [[[0 for _ in range(3)] for _ in range(160)] for _ in range(144)]

    #TEST VAR IGNORE
    test_code = 1
    test_var = 0
    test_var = 2

    # 65,536 positions
    memory = [0x00] * 0x10000

    #ROM
    cartridge_rom = [0x00] *  2000000 
    current_rom_bank = 1
    max_rom_bank = 1
    rom_banking_mode = True
    
    #RAM
    cartridge_ram = [0x00] * 64000
    ram_enabled = False #Instruction 149
    current_ram_bank = 0
    max_ram_bank = 0

    #MBC SET
    MBC_zero = False
    MBC_one = False
    MBC_two = False
    MBC_three = False


    
    #16 bit registers AF, BBC, DE HL
    def get_combined_register(self, high, low):
        # Ensure the high and low values are treated as 8-bit integers.
        high_value = self.registers[high] & 0xFF  # Mask to keep only the lower 8 bits
        low_value = self.registers[low] & 0xFF   # Mask to keep only the lower 8 bits

        # Debugging: Log sanitized values
        #print(f"Sanitized High: 0x{high_value:02X}, Sanitized Low: 0x{low_value:02X}")

        # Combine the high and low values into a 16-bit register
        combined = (high_value << 8) | low_value

        # Debugging: Log combined value
        #print(f"Combined 16-bit Value: 0x{combined:04X}")

        return combined
    def set_combined_register(self, high=h_REG, low=l_REG, value=0):
        self.registers[high] = (value >> 8) & 0xFF
        self.registers[low] = value & 0xFF
    def get_high_or_low(self, value, part):
        if part == "high":
            return (value >> 8) & 0xFF
        else:
            return value & 0xFF
    def get_combined_values(self, high, low):
        return (high << 8) | low
    def set_bit(self, value, bit_position):
    # Use bitwise OR to set the bit at the specified position to 1
        return value | (1 << bit_position)
    def reset_bit(self, value, bit_position):
    # Use bitwise OR to set the bit at the specified position to 1
        return value & ~(1 << bit_position)
    def check_bit(self, value, bit_position):
        # Use bitwise AND to check if the specific bit is 1
        return (value & (1 << bit_position)) != 0
    
    #Flags (z)ero - 7, (n)Subtraction - 6, (h)Half Carry - 5, (c)Carry - 4

    def get_flag(self,flag):
        if(flag==z_FLAG):
            return (self.registers["f"] >> 7) & 1
        elif(flag==n_FLAG):
            return (self.registers["f"] >> 6) & 1
        elif(flag==h_FLAG):
            return (self.registers["f"] >> 5) & 1
        elif(flag==c_FLAG):
            return (self.registers["f"] >> 4) & 1
        
    def set_flag(self, flag, value):
        if(flag==z_FLAG):
            if value == 1:
                self.registers["f"] |= (1 << 7)
            else:
                self.registers["f"]  &= ~(1 << 7)
        elif(flag==n_FLAG):
            if value == 1:
                self.registers["f"] |= (1 << 6)
            else:
                self.registers["f"]  &= ~(1 << 6)
        elif(flag==h_FLAG):
            if value == 1:
                self.registers["f"] |= (1 << 5)
            else:
                self.registers["f"]  &= ~(1 << 5)
        elif(flag==c_FLAG):
            if value == 1:
                self.registers["f"] |= (1 << 4)
            else:
                self.registers["f"]  &= ~(1 << 4)
        self.registers["f"] &= 0xF0 #setting lower 4 bits 0 just in case


    
    def set_MBC(self, value):
        if value == 1 or value == 2 or value == 3:
            self.MBC_one = True
            print("MBC 1")
        elif value == 0x5 or value == 0x06:
            self.MBC_two = True
            print("MBC 2")
        elif value == 0:
            self.MBC_zero = True
            print("MBC 0")
        elif value == 0x0F or value == 0x10 or value == 0x11 or value == 0x12 or value == 0x13:
            self.MBC_three = True
            print("MBC 3")


    # GameBoy Memory Areas
    # 	$FFFF 	Interrupt Enable Flag
    # 	$FF80-$FFFE 	Zero Page - 127 bytes
    # 	$FF00-$FF7F 	Hardware I/O Registers
    # 	$FEA0-$FEFF 	Unusable Memory
    # 	$FE00-$FE9F 	OAM - Object Attribute Memory
    # 	$E000-$FDFF 	Echo RAM - Reserved, Do Not Use
    # 	$D000-$DFFF 	Internal RAM - Bank 1-7 (switchable - CGB only)
    # 	$C000-$CFFF 	Internal RAM - Bank 0 (fixed)
    # 	$A000-$BFFF 	Cartridge RAM (If Available)
    # 	$9C00-$9FFF 	BG Map Data 2
    # 	$9800-$9BFF 	BG Map Data 1
    # 	$8000-$97FF 	Character RAM
    # 	$4000-$7FFF 	Cartridge ROM - Switchable Banks 1-xx
    # 	$0150-$3FFF 	Cartridge ROM - Bank 0 (fixed)
    # 	$0100-$014F 	Cartridge Header Area
    # 	$0000-$00FF 	Restart and Interrupt Vectors


    #######################################LOG FILES TESTING########################

    #region LOG FILE FUNCS

    def open_log(self, file_path):
        self.log_file = open(file_path, "r")

    def close_log(self):
        if self.log_file:
            self.log_file.close()

    def read_log_line(self):
        if self.log_file:
            return self.log_file.readline().strip()
        return None
    
    def parse_log_line(self, line):
        if not line:
            return None
        parts = line.split()
        parsed = {
            "a": int(parts[1], 16),
            "f": int(parts[3], 16),
            "b": int(parts[5], 16),
            "c": int(parts[7], 16),
            "d": int(parts[9], 16),
            "e": int(parts[11], 16),
            "h": int(parts[13], 16),
            "l": int(parts[15], 16),
            "sp": int(parts[17], 16),
            "pc": int(parts[19].split(":")[1], 16)
        }
        return parsed

    def compare_registers(self, log_data):
        misMatch = False
        for reg in self.registers:
            emulator_value = self.registers[reg]
            log_value = log_data[reg]
            if emulator_value != log_value:
                print(f"Mismatch in {reg.upper()}: Emulator={emulator_value:02X}, Log={log_value:02X}")
                misMatch = True

        # Compare SP and PC separately
        if self.stack_pointer != log_data["sp"]:
            print(f"Mismatch in SP: Emulator={self.stack_pointer:04X}, Log={log_data['sp']:04X}")
            misMatch = True
        if self.program_counter != log_data["pc"]:
            print(f"Mismatch in PC: Emulator={self.program_counter:04X}, Log={log_data['pc']:04X}")
            #misMatch = True
        
        if misMatch:
            to_print = str(self.test_code) + " A: 0" + str(hex(self.registers[a_REG])) + " F: " + str(hex(self.registers[f_REG])) + " B: " + str(hex(self.registers[b_REG])) +" C: " + str(hex(self.registers[c_REG])) +" D: " + str(hex(self.registers[d_REG])) +" E: " + str(hex(self.registers[e_REG])) +" H: " + str(hex(self.registers[h_REG])) +" L: " + str(hex(self.registers[l_REG]))
            to_print = to_print + " SP: " + str(hex(self.stack_pointer)) + " PC: " + str(hex(self.program_counter)) + " OPCODE: " + str(hex(self.read_memory(self.program_counter)) + " " + self.current_Opcode.name)
            to_print = to_print + " (" + str(hex(self.read_memory(self.program_counter + 1))) + " " + str(hex(self.read_memory(self.program_counter + 2))) + " " + str(hex(self.read_memory(self.program_counter + 3))) + ")"
            
            print(to_print)
            print("ooopsy poopsy")
            quit()

    #endregion


    def set_rom_size(self, value):
        if value == 0:
            #no banking
            pass
        elif value == 1:
            self.max_rom_bank = 4
        elif value == 2:
            self.max_rom_bank = 8
        elif value == 3:
            self.max_rom_bank = 16
        elif value == 4:
            self.max_rom_bank = 32
        elif value == 5:
            self.max_rom_bank = 64
        elif value == 6:
            self.max_rom_bank = 128
        elif value == 7:
            self.max_rom_bank = 256
        elif value == 8:
            self.max_rom_bank = 512


    def set_ram(self, value):
        if value == 0x00 or value == 1:
            self.ram_enabled = False
            print("RAM Disabled")
        elif value == 0x02:
            self.ram_enabled = True
            self.max_ram_bank = 1
            print("RAM Enabled - 1 Bank")
        elif value == 0x03:
            self.ram_enabled = True
            self.max_ram_bank = 4
            print("RAM Enabled - 4 Banks")
        elif value == 0x04:
            self.ram_enabled = True
            self.max_ram_bank = 16
            print("RAM Enabled - 16 Banks")
        elif value == 0x05:
            self.ram_enabled = True
            self.max_ram_bank = 8
            print("RAM Enabled - 8 Banks")

    def read_memory(self, address):
        #detect ROM Bank Access
        
        if address <= 0x7FFF:
                if address <= 0x3FFF:
                    return self.cartridge_rom[address]
                else:
                    new_add = address - 0x4000
                    return self.cartridge_rom[new_add + (self.current_rom_bank * 0x4000)]
        #detect RAM Bank Access
        elif address >= 0xA000 and address <= 0xBFFF:
                new_add = address - 0xA000
                return self.cartridge_ram[new_add + (self.current_ram_bank*0x2000)]
        #return mem address
        return self.memory[address]
    

    def handle_ram_banking(self, address, value):
        # Enable RAM if $A is in the lower 4 bits
        if self.MBC_two and (address & 0x100) == 0:
            if (value & 0xF) == 0xA:
                self.ram_enabled = True
            else:
                self.ram_enabled = False
        elif not self.MBC_two:
            if (value & 0xF) == 0xA:
                self.ram_enabled = True
            else:
                self.ram_enabled = False

    def write_memory(self, address, value):

        #TESTING

        

        if address == 0xff01:
            self.memory[address] = value
            print(hex(value))

        if address < 0x8000:
            # RAM Enable
            if address <= 0x1FFF:
                self.handle_ram_banking(address, value)
            # ROM Bank Change - Low
            elif 0x2000 <= address <= 0x3FFF:
                if self.MBC_two:
                    self.current_rom_bank = value & 0xF
                    if self.current_rom_bank == 0:
                        self.current_rom_bank = 1
                else:
                    lower = value & 0x1F
                    self.current_rom_bank &= 0xE0  # Clear lower 5 bits
                    self.current_rom_bank |= lower
                    if self.current_rom_bank == 0:
                        self.current_rom_bank = 1
            # RAM Bank or High ROM Bank Change
            elif 0x4000 <= address <= 0x5FFF:
                if self.rom_banking_mode:
                    self.current_rom_bank &= 0x1F  # Clear upper 3 bits
                    high_bits = (value & 0xE0)  # Extract high bits
                    self.current_rom_bank |= high_bits
                    if self.current_rom_bank == 0:
                        self.current_rom_bank = 1
                else:
                    self.current_ram_bank = value & 0x03  # Use only 2 bits for RAM bank
            # Banking Mode Select
            elif 0x6000 <= address <= 0x7FFF:
                self.rom_banking_mode = value & 0x1
                if self.rom_banking_mode:
                    self.current_ram_bank = 0


        #HANDLE CLOCK FREQUENCY CHANGE
        elif address == 0xff07:
            old_frequency = self.clock_get_frequency()
            self.memory[address] = value
            new_frequency = self.clock_get_frequency()

            if old_frequency != new_frequency:
                self.clock_set_frequency()
                self.M_TIMER_VAR = 0

        #Writing to Divider Register equals RESET
        elif address == 0xff04:
            self.memory[0xff04] = 0x0
            #it laso resets the TIMER
            self.memory[TIMER_COUNTER_ADDRESS] = 0x0
             




        #RESET Current scanline if written to
        elif address == 0xFF44:
            self.memory[address] = 0

        #INITIATE A DMA TRANSER - READ SPRITE DATA REGARDLESS OF CYCLE TIMES
        elif address == 0xFF46:
            self.DO_DMA_TRANSFER(value)
        #protected nintendo mem
        elif address >= 0xFEA0 and address <= 0xFEFF:
            pass
        #echo ram - duplicate values of RAM
        elif address >= 0xE000 and address <= 0xFDFF:
            self.memory[address] = value
            self.memory[address - 0x2000] = value

        #Write to RAM if enabled
        elif address >= 0xA000 and address < 0xC000:
            if(self.ram_enabled):
                new_add = address - 0xA000
                self.cartridge_ram[new_add + (self.current_ram_bank*0x2000)] = value

        #WRITE somewhere thats not RAM OR ROM
        else:
            self.memory[address] = value


    def read_rom_header(self):

        #TITLE
        hex_string = ""
        for i in range(0x0134, 0x0143+1):
            # Convert each byte to a 2-digit hex string and append it
            hex_string += f"{self.read_memory(i):02x}"

        # Convert the hex string to bytes
        byte_string = bytes.fromhex(hex_string)

        # Decode bytes to an ASCII string
        ascii_string = byte_string.decode("ASCII")
        print("Title Code: " + ascii_string)

        #MANUFACTURER CODE
        hex_string = ""
        for i in range(0x013F, 0x0142+1):
            # Convert each byte to a 2-digit hex string and append it
            hex_string += f"{self.read_memory(i):02x}"

        # Convert the hex string to bytes
        byte_string = bytes.fromhex(hex_string)

        # Decode bytes to an ASCII string
        ascii_string = byte_string.decode("ASCII")
        print("Manufact Code: " + ascii_string)

        #PUBLISHER CODE
        hex_string = ""
        for i in range(0x0144, 0x0145+1):
            # Convert each byte to a 2-digit hex string and append it
            hex_string += f"{self.read_memory(i):02x}"

        # Convert the hex string to bytes
        byte_string = bytes.fromhex(hex_string)

        # Decode bytes to an ASCII string
        ascii_string = byte_string.decode("ASCII")
        print("Publisher Code: " + ascii_string)

        #SET MBC 
        self.set_MBC(self.read_memory(0x0147))

        #SET RAM
        self.set_ram(self.read_memory(0x0149))
        #READ Destination Code
        if hex(self.read_memory(0x014A)) == 0x00:
            print("Destination CODE: Japan")
        else:
            print("Destination Code: America")
        #Read License Code
        print("Licensee Code: " + hex(self.read_memory(0x014B)))
        


    def load_rom(self, rom_path):
        """
        Loads a Game Boy ROM into the emulator's memory.

        :param rom_path: Path to the ROM file
        """

            # Read the ROM file
        with open(rom_path, "rb") as rom_file:
             rom_data = rom_file.read()

            # Store the rest of the ROM for banking (if applicable)
        self.cartridge_rom = rom_data  # Store the full ROM in case of MBC banking
        print("loaded")
        


        # #test data
        # self.cartridge_rom = bytearray(self.cartridge_rom)
        # self.cartridge_rom[0x100] = 0xC3


    def init(self):
        #set the starting instructionS

        #program counters
        gb.program_counter = 0x0100
        gb.stack_pointer = 0xFFFE

        #set 8 bit regs
        gb.registers["a"] = 0x01
        gb.registers["b"] = 0x00
        gb.registers["c"] = 0x13
        gb.registers["d"] = 0x00
        gb.registers["e"] = 0xD8
        gb.registers["h"] = 0x01
        gb.registers["l"] = 0x4D

        #set flags
        self.set_flag(z_FLAG, 1)
        self.set_flag(n_FLAG, 0)
        self.set_flag(h_FLAG, 0)
        self.set_flag(c_FLAG, 0)

        gb.registers["f"] = 0xB0

        self.write_memory(0xFF00, 0xCF)
        self.write_memory(0xFF01, 0x00)

        #POTENTIAL SERIAL LINK FIX
        self.write_memory(0xFF01, 0xff)

        self.write_memory(0xFF02, 0x7E)
        self.write_memory(0xFF04, 0xAB)
        self.write_memory(0xFF05, 0x00)
        self.write_memory(0xFF06, 0x00)
        self.write_memory(0xFF07, 0xF8)
        self.write_memory(0xFF0F, 0xE1)
        self.write_memory(0xFF10, 0x80)
        self.write_memory(0xFF11, 0xBF)
        self.write_memory(0xFF12, 0xF3)
        self.write_memory(0xFF13, 0xFF)
        self.write_memory(0xFF14, 0xBF)
        self.write_memory(0xFF16, 0x3F)
        self.write_memory(0xFF17, 0x00)
        self.write_memory(0xFF18, 0xFF)
        self.write_memory(0xFF19, 0xBF)
        self.write_memory(0xFF1A, 0x7F)
        self.write_memory(0xFF1B, 0xFF)
        self.write_memory(0xFF1C, 0x9F)
        self.write_memory(0xFF1D, 0xFF)
        self.write_memory(0xFF1E, 0xBF)
        self.write_memory(0xFF20, 0xFF)
        self.write_memory(0xFF21, 0x00)
        self.write_memory(0xFF22, 0x00)
        self.write_memory(0xFF23, 0xBF)
        self.write_memory(0xFF24, 0x77)
        self.write_memory(0xFF25, 0xF3)
        self.write_memory(0xFF26, 0xF1)
        self.write_memory(0xFF40, 0x91)
        self.write_memory(0xFF41, 0x85)
        self.write_memory(0xFF42, 0x00)
        self.write_memory(0xFF43, 0x00)
        self.write_memory(0xFF44, 0x00)
        self.write_memory(0xFF45, 0x00)
        self.write_memory(0xFF46, 0xFF)
        self.write_memory(0xFF47, 0xFC)
        self.write_memory(0xFF48, 0x00)
        self.write_memory(0xFF49, 0x00)
        self.write_memory(0xFF4A, 0x00)
        self.write_memory(0xFF4B, 0x00)
        self.write_memory(0xFFFF, 0x00)




    def request_interupt(self, b):
        req = self.set_bit(self.read_memory(INTERUPT_FLAG_ADDRESS), b)
        req &= 0xFF
        self.write_memory(INTERUPT_FLAG_ADDRESS, req)


    def service_interupt(self, b):
        
        self.IME = False 

        #PUSH CURRENT PROGRAM ADDRESS ONTO THE STACK
        self.stack_pointer -= 1
        self.write_memory(self.stack_pointer, self.get_high_or_low(self.program_counter, "high"))
        self.stack_pointer -= 1
        self.write_memory(self.stack_pointer, self.get_high_or_low(self.program_counter, "low"))

        if b == V_BLANK_BIT:
            self.program_counter = V_BLANK_INTERUPT_ADDRESS
        elif b == LCD_BIT:
            self.program_counter = LCD_INTERUPT_ADDRESS
        elif b == TIMER_BIT:
            self.program_counter = TIMER_INTERUPT_ADDRESS

        elif b == SERIAL_LINK_BIT:
            self.program_counter = SERIAL_LINK_INTERUPT_ADDRESS
        elif b == JOYPAD_BIT:
            self.program_counter = JOYPAD_INTERUPT_ADDRESS

        self.write_memory(INTERUPT_FLAG_ADDRESS,self.reset_bit(self.read_memory(INTERUPT_FLAG_ADDRESS), b))



    def handle_interrupts(self):
        #if Interupt IMPLEMENT BTICH
        self.HALT_MODE = False
        self.STOP_MODE = False

        if self.IME:
            interupt_reg = self.read_memory(INTERUPT_FLAG_ADDRESS)
            interupt_enabled = self.read_memory(INTERUPT_ENABLED_ADDRESS)
            
            if (interupt_reg > 0):  
                for x in range (5):
                    if self.check_bit(interupt_reg, x):
                        if self.check_bit(interupt_enabled, x):

                            self.service_interupt(x)

        
    

    def update_div_timer(self):
        # Increment the internal counter every cycle
        self.DIV_TIMER_COUNTER += 1

        # Check if it reached the threshold to increment the DIV register
        if self.DIV_TIMER_COUNTER >= 255:  # 256 cycles = 16384 Hz
            self.DIV_TIMER_COUNTER = 0  # Reset the counter
            self.memory[DIVIDER_REGISTER] = (self.memory[DIVIDER_REGISTER] + 1) & 0xFF  # Increment and wrap the DIV register

    def clock_enabled(self):

        clk = self.read_memory(TIMER_CONTROL)

        if self.check_bit(clk,2):
            return True
        else:
            return False

    def clock_get_frequency(self):
        #get the last 2 bits
        value = self.read_memory(TIMER_CONTROL)  & 0x03 
        return value

    def clock_set_frequency(self):
        frequency = self.clock_get_frequency()
        if frequency == 0:
            self.TIMER_COUNTER = 1024
        elif frequency == 1:
            self.TIMER_COUNTER = 16
        elif frequency == 2:
            self.TIMER_COUNTER = 64
        elif frequency == 3:
            self.TIMER_COUNTER = 256
        

    def update_timers(self):

        #runs every cycle
        self.update_div_timer()

        if self.clock_enabled():
            self.M_TIMER_VAR = self.M_TIMER_VAR + 4

            if self.M_TIMER_VAR >= self.TIMER_COUNTER:
                
                self.M_TIMER_VAR = 0

                #RESET TIMER COUNTER
                self.clock_set_frequency()

                #if timer overflow
                if self.read_memory(TIMER_COUNTER_ADDRESS) == 255:
                    self.write_memory(TIMER_COUNTER_ADDRESS,self.read_memory(TIMER_MODULO))
                    self.request_interupt(TIMER_BIT)
                else:
                    self.write_memory(TIMER_COUNTER_ADDRESS, self.read_memory(TIMER_COUNTER_ADDRESS) + 1)

    def DO_DMA_TRANSFER(self, value):
        address = value << 8
        for i in range(0xA0):
            self.write_memory(0xFE00 + i, self.read_memory(address + i))



    def setLCDStatus(self):
        status = self.read_memory(LCD_STATUS)

        #SET LCD MODE to 1 & set scanline to 0
        if self.is_LCD_Enabled() == False:
            self.SCANLINE_COUNTER = 456
            self.memory[CUR_SCANLINE] = 0
            status &= 252
            status = self.set_bit(status,0)
            self.write_memory(LCD_STATUS, status)
            return

        current_line = self.read_memory(CUR_SCANLINE)

        #get the first 2 bits which correlate to the 4 lcd mode periods
        current_node = status & 0x3

        mode = 0
        req_int = False

        #MODE 1
        if current_line >= 144:
            mode = 1
            status = self.set_bit(status, 0)
            status = self.reset_bit(status, 1)
            req_int = self.check_bit(status,4)
        
        else:
            # 456 cycles per scan lines and MODE 2 OAM Search takes 80 cycles. THIS DECREMENTS
            mode_2_bounds = 456-80
            # MODE 3 Takes can take a variabley 172 - 289 cycles
            mode_3_bounds = mode_2_bounds - 172

            #MODE 2
            if self.SCANLINE_COUNTER >= mode_2_bounds:
                mode = 2
                status = self.set_bit(status, 1)
                status = self.reset_bit(status, 0)
                status = self.check_bit(status, 5)
            #MODE 3
            elif self.SCANLINE_COUNTER >= mode_3_bounds:
                mode = 3
                status = self.set_bit(status,1)
                status = self.set_bit(status, 0)
            #MODE 0
            else:
                mode = 0
                status = self.reset_bit(status, 1)
                status = self.reset_bit(status, 0)
                req_int = self.check_bit(status, 3)


        #check if entered a new mode and set interupt if we did
        if req_int == True and mode != current_node:
            self.request_interupt(LCD_BIT)

        if self.read_memory(0xFF44) == self.read_memory(0xFF45):
            status = self.set_bit(status, 2)
            if self.check_bit(status, 6):
                self.request_interupt(LCD_BIT)
        else:
            status = self.reset_bit(status, 2)

        self.write_memory(LCD_STATUS, status)

    
    def is_LCD_Enabled(self):
        return self.check_bit(self.read_memory(LCD_CONTROL),7)
    



    def draw_scan_line(self):
        control = self.read_memory(0xFF40)

        if self.check_bit(control, 0):
            self.render_tiles()
        
        if self.check_bit(control, 1):
            self.render_sprites()


    def get_colour(self, colour_NUM, address):

        res = "WHITE"

        palette = self.read_memory(address)

        hi = 0 
        lo = 0

        if colour_NUM == 0:
            hi = 1 
            lo = 0
        elif colour_NUM == 1:
            hi = 3
            lo = 2
        elif colour_NUM == 2:
            hi = 5
            lo = 4
        elif colour_NUM == 3:
            hi = 7
            lo = 6

        colour = 0
        colour = self.check_bit(palette, hi) << 1
        colour |= self.check_bit(palette, lo)

        if colour == 0:
            res = "WHITE"
        elif colour == 1:
            res = "LIGHT_GRAY"
        elif colour == 2:
            res = "DARK_GRAY"
        elif colour == 3:
            res = "BLACK"

        return res

    def render_tiles(self):
        tile_Data = 0
        background_Memory = 0
        unsig = True

        scrollY = self.read_memory(SCROLL_Y)
        scrollX = self.read_memory(SCROLL_X)
        windowY = self.read_memory(WINDOW_Y)
        windowX = self.read_memory(WINDOW_X)

        using_Window = False

        #check if current line is within Y POS
        if self.check_bit(LCD_CONTROL,5):

            if windowY <= self.read_memory(CUR_SCANLINE):
                using_Window = True


        if self.check_bit(LCD_CONTROL,4):
            tile_Data = 0x8000
        else:
            tile_Data = 0x8800
            unsig = False

        if False == using_Window:
            if self.check_bit(LCD_CONTROL, 3):
                background_Memory = 0x9C00
            else:
                background_Memory = 0x9800
        else:
            if self.check_bit(LCD_CONTROL, 6):
                background_Memory = 0x9C00
            else:
                background_Memory = 0x9800


        yPos = 0

        if not using_Window:
            yPos = scrollY + self.read_memory(CUR_SCANLINE)
        else:
            yPos = self.read_memory(CUR_SCANLINE) - windowY

        
        tileRow = ((yPos // 8) & 0xFF) * 32

        for pixel in range (159):

            Xpos = pixel + scrollX

            if using_Window:

                if pixel >= windowX:
                    Xpos = pixel - windowX


            tileCol = (Xpos // 8) & 0xFF
            tileNum = 0

            tileAddress = background_Memory + tileRow + tileCol

            if unsig:
                tileNum = self.read_memory(tileAddress)
            else:
                tileNum = self.read_memory(tileAddress)
                if tileNum > 127:
                    tileNum -= 256  # Convert to signed by subtracting 256

            tileLocation = tile_Data

            if unsig:
                tileLocation += (tileNum * 16)
            else:
                tileLocation += ((tileNum+128) * 16)

            line = yPos % 8
            line *= 2
            data1 = self.read_memory(tileLocation + line)
            data2 = self.read_memory(tileLocation + line + 1)

            colourBit = Xpos % 8
            colourBit -= 7
            colourBit *= -1

            colourNum = self.check_bit(data2, colourBit)
            colourNum <<= 1
            colourNum |= self.check_bit(data1, colourBit)

            col = self.get_colour(colourNum, 0xFF47)
            red = 0
            green = 0
            blue = 0

            if col == "WHITE":
                red = 255
                green = 255
                blue = 255
            elif col =="LIGHT_GRAY":
                red = 0xCC
                green = 0xCC
                blue = 0xCC
            elif col == "DARK_GRAY":
                red = 0x77
                green = 0x77
                blue = 0x77

            finaly = self.read_memory(0xFF44)

            self.Screen_Data[finaly][pixel][0] = red
            self.Screen_Data[finaly][pixel][1] = green 
            self.Screen_Data[finaly][pixel][2] = blue
            


    def render_sprites(self):
        use8x16 = False
        if self.check_bit(LCD_CONTROL, 2):
            use8x16 = True

        for sprite in range (39):

            index = sprite * 4
            yPos = self.read_memory(0xFF00 + index) - 16
            xPos = self.read_memory(0xFE00 + index + 1) - 8

            tile_Location = self.read_memory(0xFE00 + index + 2)
            attributes = self.read_memory(0xFE00 + index + 3)

            yFlip = self.check_bit(attributes, 6)
            xFlip = self.check_bit(attributes, 5)

            y_size = 8

            if use8x16:
                y_size = 16

            if (self.read_memory(CUR_SCANLINE) >= yPos and self.read_memory(CUR_SCANLINE) < (yPos + y_size)):

                line = self.read_memory(CUR_SCANLINE) - yPos

                if yFlip:
                    line -= y_size
                    line *= -1
                
                line *= 2

                data_address = (0x8000 + (tile_Location * 16)) + line
                data1 = self.read_memory(data_address)
                data2 = self.read_memory(data_address + 1)

                for tile_pixel in range(7, -1, -1):
                    colour_bit = tile_pixel

                    if xFlip:
                        colour_bit -= 7
                        colour_bit *= -1
                    
                    colour_num = self.check_bit(data2, colour_bit)
                    colour_num <<= 1
                    colour_num |= self.check_bit(data1, colour_bit)

                    colour_address = 0xFF49 if self.check_bit(attributes, 4) else 0xFF48
                    col = self.get_colour(colour_num, colour_address)

                    if col == "WHITE":
                        continue

                    red = 0
                    blue = 0
                    green = 0

                    if col == "WHITE":
                        red = 255
                        blue = 255
                        green = 255
                    elif col == "LIGHT_GRAY":
                        red = 0xCC
                        blue = 0xCC
                        green = 0xCC
                    elif col == "DARK_GRAY":
                        red = 0x77
                        green = 0x77
                        blue = 0x77


                    xPix = 0 - tile_pixel
                    xPix += 7

                    pixel = xPos + xPix


                    self.Screen_Data[self.read_memory(CUR_SCANLINE)][pixel][0] = red
                    self.Screen_Data[self.read_memory(CUR_SCANLINE)][pixel][1] = green 
                    self.Screen_Data[self.read_memory(CUR_SCANLINE)][pixel][2] = blue

                    

    def update_graphics(self):
        
        self.setLCDStatus()

        if self.is_LCD_Enabled():
            self.SCANLINE_COUNTER -= 4
        else:
            return
        
        if self.SCANLINE_COUNTER <= 0:
            #increase current scanline
            current_scanline = self.memory[CUR_SCANLINE]
            self.memory[CUR_SCANLINE] = self.memory[CUR_SCANLINE] + 1

            self.SCANLINE_COUNTER = 456

            #Check for vertical blank period
            if current_scanline == 144:
                self.request_interupt(V_BLANK_BIT)
            
            elif current_scanline > 153:
                self.memory[current_scanline] = 0

            elif current_scanline < 143:
                self.draw_scan_line()


    def render_screen(self):
        screen_data_np = np.transpose(
    np.array(self.Screen_Data, dtype=np.uint8),
    (1, 0, 2)
)

        surface = pygame.surfarray.make_surface(screen_data_np)
        surface = pygame.transform.scale(surface, (SCREEN_WIDTH, SCREEN_HEIGHT))
        screen.blit(surface,(0,0))
        pygame.display.flip()


    def MAIN(self):
        self.t_cycle = 0

        while self.t_cycle < self.max_t_cycle:
            


            #self.memory[0xFF44] = 0x90

            if not self.HALT_MODE or not self.STOP_MODE:
                # Execute one instruction CYCLE
                self.execute_cycle()

            # Periodic updates that must run in sync with CPU
            self.update_timers()


            self.update_graphics()

            #ensure the PC OR SP does not change during multi step opcodes
            if self.current_Opcode == None:
                self.handle_interrupts()

            #print(str(self.check_bit(self.read_memory(INTERUPT_FLAG_ADDRESS), V_BLANK_BIT)) + str(self.check_bit(self.read_memory(INTERUPT_FLAG_ADDRESS), LCD_BIT)) + str(self.check_bit(self.read_memory(INTERUPT_FLAG_ADDRESS), TIMER_BIT)) + str(self.check_bit(self.read_memory(INTERUPT_FLAG_ADDRESS), SERIAL_LINK_BIT)) + str(self.check_bit(self.read_memory(INTERUPT_FLAG_ADDRESS), JOYPAD_BIT)))
            #print(str(self.check_bit(self.read_memory(INTERUPT_ENABLED_ADDRESS), V_BLANK_BIT)) + str(self.check_bit(self.read_memory(INTERUPT_ENABLED_ADDRESS), LCD_BIT)) + str(self.check_bit(self.read_memory(INTERUPT_ENABLED_ADDRESS), TIMER_BIT)) + str(self.check_bit(self.read_memory(INTERUPT_ENABLED_ADDRESS), SERIAL_LINK_BIT)) + str(self.check_bit(self.read_memory(INTERUPT_ENABLED_ADDRESS), JOYPAD_BIT)))
            
            #print(to_print)

            #BLARG TESTS
            #print(str(hex(self.read_memory(0xFF02))))
            # if self.test_code > 254080 :
            #      quit()
                


        #Render the screen once per frame
        self.render_screen()


    def execute_cycle(self):


        #get Opcode and increase PC
        if self.current_Opcode is None:
            #print("OPCODE~ " + str(hex(self.read_memory(self.program_counter))))


            self.current_Opcode = self.opcode_table[self.read_memory(self.program_counter)]


            to_print = str(self.test_code) + " A: 0" + str(hex(self.registers[a_REG])) + " F: " + str(hex(self.registers[f_REG])) + " B: " + str(hex(self.registers[b_REG])) +" C: " + str(hex(self.registers[c_REG])) +" D: " + str(hex(self.registers[d_REG])) +" E: " + str(hex(self.registers[e_REG])) +" H: " + str(hex(self.registers[h_REG])) +" L: " + str(hex(self.registers[l_REG]))
            to_print = to_print + " SP: " + str(hex(self.stack_pointer)) + " PC: " + str(hex(self.program_counter)) + " OPCODE: " + str(hex(self.read_memory(self.program_counter)) + " " + self.current_Opcode.name)
            to_print = to_print + " (" + str(hex(self.read_memory(self.program_counter + 1))) + " " + str(hex(self.read_memory(self.program_counter + 2))) + " " + str(hex(self.read_memory(self.program_counter + 3))) + ")"
            
            #print(to_print)
            




            # #PRINT BLARG TEST RESULTS
            # if self.read_memory(0xff02) == 0x81 or self.read_memory(0xFF01) != self.test_var:
            #     print(str(hex(self.read_memory(0xFF01))))
            #     self.test_var = self.read_memory(0xFF01)

            # if self.program_counter > 0x63:
            #     #print(self.current_Opcode.name)
            #     self.test_code += 1
            #     log_line = self.read_log_line()
            #     if log_line:
            #         log_data = self.parse_log_line(log_line)
            #         self.compare_registers(log_data)


            self.increase_program_counter()
            self.step_index = 0
            
            #Flag next value as CB
            if self.current_Opcode.code  == 0xCB:
                self.current_Opcode = self.cb_opcode_table[self.read_memory(self.program_counter)]
                self.increase_program_counter()

        #execute current step of Opcode
        step = self.current_Opcode.steps[self.step_index]
        step()
        self.t_cycle += 4

        #advance to the enxt step or reset the opcode
        self.step_index += 1
        if self.step_index >= len(self.current_Opcode.steps):
            if self.re_enable_ime_callback:
                if self.re_enable_ime_exeuction_wait == self.current_Opcode:
                    self.re_enable_ime_callback = False
                    self.IME = True  
            self.current_Opcode = None

    def increase_program_counter(self):
        self.program_counter +=1



    #region Arithmetic FLAG HELPER FUNCS

    #8bit result = value 1 - value 2
    #8bit MASK
    #resutl &= 0xFF
    #16 bit MASK
    #resutl &= 0xFFFF
    def set_flags_add_8bit(self, result, value1, value2):
        """
        Set H and C flags for 8-bit addition.
        
        Args:
            result (int): The result of the addition (can exceed 8 bits before masking).
            value1 (int): The first operand (8-bit).
            value2 (int): The second operand (8-bit).
        """
        # Half-carry: Check carry from bit 3 to bit 4
        self.set_flag('h', ((value1 & 0xF) + (value2 & 0xF)) > 0xF)

        # Carry: Check carry from bit 7 to bit 8
        self.set_flag('c', (value1 + value2) > 0xFF)


    def set_flags_add_16bit(self, result, value1, value2):
        """
        Set H and C flags for 16-bit addition.
        
        Args:
            result (int): The result of the addition (can exceed 16 bits before masking).
            value1 (int): The first operand (16-bit).
            value2 (int): The second operand (16-bit).
        """
        # Half-carry: Check carry from bit 11 to bit 12
        self.set_flag('h', ((value1 & 0xFFF) + (value2 & 0xFFF)) > 0xFFF)

        # Carry: Check carry from bit 15 to bit 16
        self.set_flag('c', (value1 + value2) > 0xFFFF)


    def set_flags_sub_8bit(self, result, value1, value2):
        """
        Set H and C flags for 8-bit subtraction.
        
        Args:
            result (int): The result of the subtraction (can go below 0 before masking).
            value1 (int): The first operand (8-bit).
            value2 (int): The second operand (8-bit).
        """
        # Half-carry: Check borrow from bit 4
        self.set_flag('h', (value1 & 0xF) < (value2 & 0xF))

        # Carry: Check borrow from bit 8
        self.set_flag('c', value1 < value2)


    def set_flags_sub_16bit(self, result, value1, value2):
        """
        Set H and C flags for 16-bit subtraction.
        
        Args:
            result (int): The result of the subtraction (can go below 0 before masking).
            value1 (int): The first operand (16-bit).
            value2 (int): The second operand (16-bit).
        """
        # Half-carry: Check borrow from bit 12
        self.set_flag('h', (value1 & 0xFFF) < (value2 & 0xFFF))

        # Carry: Check borrow from bit 16
        self.set_flag('c', value1 < value2)

    #endregion

    #--------------------------------------------------MISC------------------------------------------------------------------------------------------------------

    #region SYSTEM OPCODES
    def NOP(self):
        def step1():
           pass
        return [step1]
    def CCF(self):
        def step1():
            if(self.get_flag(c_FLAG) == True):
                self.set_flag(c_FLAG, 0)
            else:
                self.set_flag(c_FLAG, 1)

            self.set_flag(h_FLAG, 0)
            self.set_flag(n_FLAG, 0)
        return [step1]
    def CPL(self):
        def step1():
            self.registers[a_REG] = ~ self.registers[a_REG] & 0xFF
            self.set_flag(n_FLAG,1)
            self.set_flag(h_FLAG,1)
        return [step1]
    
    
    def DAA(self):
        def step1():
            a = self.registers[a_REG]
            correction = 0

            # Determine correction based on flags
            if self.get_flag(h_FLAG) or (not self.get_flag(n_FLAG) and (a & 0x0F) > 9):
                correction |= 0x06
            if self.get_flag(c_FLAG) or (not self.get_flag(n_FLAG) and a > 0x99):
                correction |= 0x60

            # Apply correction (addition or subtraction)
            if self.get_flag(n_FLAG):  # Subtraction
                a -= correction
            else:  # Addition
                a += correction

            # Mask to 8 bits
            a &= 0xFF

            # Update the accumulator
            self.registers[a_REG] = a

            # Update flags
            self.set_flag(z_FLAG, a == 0)  # Zero flag
            self.set_flag(h_FLAG, False)  # Half-Carry flag always cleared
            self.set_flag(c_FLAG, correction >= 0x60)  # Carry flag based on correction

        return [step1]
    
    def DI(self):
        def step1():
            self.IME = False
        return [step1]
    
    def EI(self):
        def step1():
            self.re_enable_ime_callback = True
            op_code_wait = self.opcode_table[self.read_memory(self.program_counter)]
            if op_code_wait == 0xCB:
                op_code_wait = self.cb_opcode_table[self.read_memory(self.program_counter + 1)]

            self.re_enable_ime_exeuction_wait = op_code_wait
        return [step1]
    
    def HALT(self):
        def step1():
            self.HALT_MODE = True
        return [step1]
    
    def SCF(self):
        def step1():
            self.set_flag(c_FLAG, 1)
            self.set_flag(n_FLAG, 0)
            self.set_flag(h_FLAG, 0)
        return [step1]
    def STOP(self):
        def step1():
            self.STOP_MODE = True
            self.increase_program_counter()
        return [step1]
   
    #endregion

    #--------------------------------------------------Jumps & Subroutines-----------------------------------------------------------------------------------------
    #region JUMPS & SUBROUTINE CALLS
    def CALL(self):
        lsb = 0
        msb = 0
        nn = 0
        def step1():
            #PC already increased
            nonlocal lsb
            lsb = self.read_memory(self.program_counter)
            self.increase_program_counter()
        def step2():
            nonlocal msb
            msb = self.read_memory(self.program_counter)
            self.increase_program_counter()
        def step3():
            self.stack_pointer = self.stack_pointer - 1
        def step4():
            nonlocal msb
            self.write_memory(self.stack_pointer,self.get_high_or_low(self.program_counter, "high"))
            self.stack_pointer = self.stack_pointer - 1
        def step5():
            nonlocal lsb
            self.write_memory(self.stack_pointer,self.get_high_or_low(self.program_counter, "low"))
        def step6():
            nonlocal nn, msb, lsb
            nn = self.get_combined_values(msb, lsb)
            self.program_counter = nn
        return[step1,step2,step3,step4,step5,step6]
    
    def CALL_CC(self):
        lsb = 0
        msb = 0
        nn = 0

        def step1():
            #PC already increased
            nonlocal lsb
            lsb = self.read_memory(self.program_counter)
            self.increase_program_counter()
        def step2():
            nonlocal msb
            msb = self.read_memory(self.program_counter)
            self.increase_program_counter()

            if self.current_Opcode.code == 0xC4: #NZ
                if self.get_flag(z_FLAG) == 0:
                    pass
                else:
                    self.step_index = len(self.current_Opcode.steps)
            elif self.current_Opcode.code == 0xD4: #NC
                if self.get_flag(c_FLAG) == 0:
                    pass
                else:
                    self.step_index = len(self.current_Opcode.steps)         
            elif self.current_Opcode.code == 0xCC: #Z
                if self.get_flag(z_FLAG) == 1:
                    pass
                else:
                    self.step_index = len(self.current_Opcode.steps)
            elif self.current_Opcode.code == 0xDC: #C
                if self.get_flag(c_FLAG) == 1:
                    pass
                else:
                    self.step_index = len(self.current_Opcode.steps)

        def step3():
            self.stack_pointer = self.stack_pointer - 1
        def step4():
            nonlocal msb
            self.write_memory(self.stack_pointer,self.get_high_or_low(self.program_counter, "high"))
            self.stack_pointer = self.stack_pointer - 1
        def step5():
            nonlocal lsb
            self.write_memory(self.stack_pointer,self.get_high_or_low(self.program_counter, "low"))
        def step6():
            nonlocal nn, msb, lsb
            nn = self.get_combined_values(msb, lsb)
            self.program_counter = nn
        return[step1,step2,step3,step4,step5,step6]       

    def JP_HL(self):
        def step1():
            self.program_counter = self.get_combined_register(h_REG, l_REG)
        return [step1]
    
    def JP(self):
        lsb = 0
        msb = 0
        nn = 0
        def step1():
            nonlocal lsb
            lsb = self.read_memory(self.program_counter)
            self.increase_program_counter()
        def step2():
            nonlocal msb
            msb = self.read_memory(self.program_counter)
            self.increase_program_counter()
        def step3():
            pass
        def step4():
            nonlocal nn, msb, lsb
            nn = self.get_combined_values(msb, lsb)
            nn &= 0xFFFF
            self.program_counter = nn

        return [step1, step2, step3, step4]
    
    def JP_CC(self):
        lsb = 0
        msb = 0
        nn = 0
        def step1():
            nonlocal lsb
            lsb = self.read_memory(self.program_counter)
            self.increase_program_counter()
        def step2():
            nonlocal msb
            msb = self.read_memory(self.program_counter)
            self.increase_program_counter()

            if self.current_Opcode.code == 0xC2: #NZ
                if self.get_flag(z_FLAG) == 0:
                    pass
                else:
                    self.step_index = len(self.current_Opcode.steps)
            elif self.current_Opcode.code == 0xD2: #NC
                if self.get_flag(c_FLAG) == 0:
                    pass
                else:
                    self.step_index = len(self.current_Opcode.steps)         
            elif self.current_Opcode.code == 0xCA: #Z
                if self.get_flag(z_FLAG) == 1:
                    pass
                else:
                    self.step_index = len(self.current_Opcode.steps)
            elif self.current_Opcode.code == 0xDA: #C
                if self.get_flag(c_FLAG) == 1:
                    pass
                else:
                    self.step_index = len(self.current_Opcode.steps)
        def step3():
            pass
        def step4():
            nonlocal nn, msb, lsb
            nn = self.get_combined_values(msb, lsb)
            self.program_counter = nn

        return [step1, step2, step3, step4]     

    def JR(self):
        nn = 0
        def step1():
            nonlocal nn
            nn = self.read_memory(self.program_counter)
            self.increase_program_counter()
        def step2():
            nonlocal nn
            signed_offset = nn if nn < 0x80 else nn - 0x100
            self.program_counter += signed_offset
        def step3():
            pass
        return [step1, step2, step3]
    
    def JR_CC(self):
        nn = 0
        def step1():
            nonlocal nn
            nn = self.read_memory(self.program_counter)
            self.increase_program_counter()
        def step2():
            nonlocal nn
            if self.current_Opcode.code == 0x20: #NZ
                if self.get_flag(z_FLAG) == 0:
                    pass
                else:
                    self.step_index = len(self.current_Opcode.steps)
            elif self.current_Opcode.code == 0x30: #NC
                if self.get_flag(c_FLAG) == 0:
                    pass
                else:
                    self.step_index = len(self.current_Opcode.steps)         
            elif self.current_Opcode.code == 0x28: #Z
                if self.get_flag(z_FLAG) == 1:
                    pass
                else:
                    self.step_index = len(self.current_Opcode.steps)
            elif self.current_Opcode.code == 0x38: #C
                if self.get_flag(c_FLAG) == 1:
                    pass
                else:
                    self.step_index = len(self.current_Opcode.steps)
            
            if self.step_index != len(self.current_Opcode.steps):
                signed_offset = nn if nn < 0x80 else nn - 0x100
                self.program_counter += signed_offset
        def step3():
            pass
        return [step1, step2, step3]
    
    def RET(self):
        lsb = 0
        msb = 0
        nn = 0
        def step1():
            nonlocal lsb
            lsb = self.read_memory(self.stack_pointer)
            self.stack_pointer += 1
            
        def step2():
            nonlocal msb
            msb = self.read_memory(self.stack_pointer)
            self.stack_pointer  += 1
            
        def step3():
            self.program_counter = self.get_combined_values(msb, lsb)

        return [step1, step2, step3]
    def RET_CC(self):
        lsb = 0
        msb = 0

        def step1():
            if self.current_Opcode.code == 0xC0: #NZ
                if self.get_flag(z_FLAG) == 0:
                    pass
                else:
                    self.step_index = len(self.current_Opcode.steps)
            elif self.current_Opcode.code == 0xD0: #NC
                if self.get_flag(c_FLAG) == 0:
                    pass
                else:
                    self.step_index = len(self.current_Opcode.steps)         
            elif self.current_Opcode.code == 0xC8: #Z
                if self.get_flag(z_FLAG) == 1:
                    pass
                else:
                    self.step_index = len(self.current_Opcode.steps)
            elif self.current_Opcode.code == 0xD8: #C
                if self.get_flag(c_FLAG) == 1:
                    pass
                else:
                    self.step_index = len(self.current_Opcode.steps) 
        def step2():
            nonlocal lsb
            lsb = self.read_memory(self.stack_pointer)
            self.stack_pointer += 1
            
        def step3():
            nonlocal msb
            msb = self.read_memory(self.stack_pointer)
            self.stack_pointer  += 1
            
        def step4():
            nonlocal msb, lsb
            self.program_counter = self.get_combined_values(msb, lsb)

        return [step1, step2, step3, step4]
    
    def RET_I(self):
        lsb = 0
        msb = 0
        nn = 0
        def step1():
            nonlocal lsb
            lsb = self.read_memory(self.stack_pointer)
            self.stack_pointer += 1
            
        def step2():
            nonlocal msb
            msb = self.read_memory(self.stack_pointer)
            self.stack_pointer  += 1
            
        def step3():
            nonlocal msb, lsb, nn
            self.program_counter = self.get_combined_values(msb, lsb)
            self.IME = True
        return [step1, step2, step3]
    
    def RST(self, address):
        def step1():
            self.stack_pointer -= 1
            self.write_memory(self.stack_pointer, (self.program_counter >> 8) & 0xFF)
            


        def step2():
            self.stack_pointer -= 1
            self.write_memory(self.stack_pointer, self.program_counter & 0xFF)
            


        def step3():
            self.program_counter = address


        def step4():
            pass
        return [step1, step2, step3, step4]
    
    #endregion

    #--------------------------------------------------Stack Operations-----------------------------------------------------------------------------------------------------------
    
    #region STACK OPS
    
    def POP(self):
        lsb = 0
        msb = 0
        def step1():
            nonlocal lsb
            lsb = self.read_memory(self.stack_pointer)
            self.stack_pointer += 1
        def step2():
            nonlocal msb, lsb
            msb = self.read_memory(self.stack_pointer)
            self.stack_pointer += 1

            if self.current_Opcode.code == 0xC1:
                self.registers[b_REG] = msb
                self.registers[c_REG] = lsb
            elif self.current_Opcode.code == 0xD1:
                self.registers[d_REG] = msb
                self.registers[e_REG] = lsb
            elif self.current_Opcode.code == 0xE1:
                self.registers[h_REG] = msb
                self.registers[l_REG] = lsb
            elif self.current_Opcode.code == 0xF1:
                self.registers[a_REG] = msb
                self.registers[f_REG] = lsb & 0xF0  #Ensure lower nibble is 0
        def step3():
            pass
        return [step1, step2, step3]

    def PUSH(self):
        lsb = 0
        msb = 0
        def step1():
            self.stack_pointer -= 1
        def step2():
            if self.current_Opcode.code == 0xC5:
                self.write_memory(self.stack_pointer,self.registers[b_REG])
            elif self.current_Opcode.code == 0xD5:
                self.write_memory(self.stack_pointer,self.registers[d_REG])
            elif self.current_Opcode.code == 0xE5:
                self.write_memory(self.stack_pointer,self.registers[h_REG])
            elif self.current_Opcode.code == 0xF5:
                self.write_memory(self.stack_pointer,self.registers[a_REG])
            
            self.stack_pointer -=1

        def step3():
            if self.current_Opcode.code == 0xC5:
                self.write_memory(self.stack_pointer,self.registers[c_REG])
            elif self.current_Opcode.code == 0xD5:
                self.write_memory(self.stack_pointer,self.registers[e_REG])
            elif self.current_Opcode.code == 0xE5:
                self.write_memory(self.stack_pointer,self.registers[l_REG])
            elif self.current_Opcode.code == 0xF5:
                self.write_memory(self.stack_pointer,self.registers[f_REG])
        def step4():
            pass
        return [step1, step2, step3, step4]
    
    #endregion

    #--------------------------------------------------8-BIT LOADS-------------------------------------------------------------------------------------------------------------------

    #region 8-bit LOAD

    def LD(self):
        def step1():
            dest = (self.current_Opcode.code >> 3) & 0x07
            src =  self.current_Opcode.code & 0x07

            dest_reg = LD_REGISTERS[dest]
            src_reg = LD_REGISTERS[src]

            self.registers[dest_reg] = self.registers[src_reg]

        return [step1]
    
    def LD_HL_R(self):
        src_reg = a_REG
        def step1():
            nonlocal src_reg
            src = self.current_Opcode.code & 0x07
            src_reg = LD_REGISTERS[src]
        def step2():
            nonlocal src_reg
            self.write_memory(self.get_combined_register(h_REG,l_REG),self.registers[src_reg])
        return[step1, step2]
    def LD_R_HL(self):
        dest_reg = a_REG
        def step1():
            nonlocal dest_reg
            dest = (self.current_Opcode.code >> 3) & 0x07
            dest_reg = LD_REGISTERS[dest]

        def step2():
            nonlocal dest_reg

            self.registers[dest_reg] = self.read_memory(self.get_combined_register(h_REG,l_REG))
        return[step1, step2]
    def LD_R_N(self):
        nn = 0
        dest_reg = a_REG
        def step1():
            nonlocal dest_reg, nn
            nn = self.read_memory(self.program_counter)
            self.increase_program_counter()
            dest = (self.current_Opcode.code >> 3) & 0x07
            dest_reg = LD_REGISTERS[dest]

        def step2():
            nonlocal nn, dest_reg
            self.registers[dest_reg] = nn
        return[step1, step2]
    
    def LDH_A_N(self):
       
        nn = 0
        def step1():
            nonlocal nn
            nn = self.read_memory(self.program_counter)
            self.increase_program_counter()
        def step2():
            nonlocal nn
            #print("ADDRESS " + str(hex(self.get_combined_values(0xFF, nn))))
            #print(str(hex(self.read_memory(self.get_combined_values(0xFF, nn)))))
            #print(str(bin(self.read_memory(self.get_combined_values(0xFF, nn)))))
            #print(str(self.read_memory(self.get_combined_values(0xFF, nn))))
            self.registers[a_REG] = self.read_memory(self.get_combined_values(0xFF, nn))
        def step3():
            pass

        return[step1, step2, step3]

    def LDH_N_A(self):
        nn = 0
        def step1():
            nonlocal nn
            nn = self.read_memory(self.program_counter)
            self.increase_program_counter()
        def step2():
            nonlocal nn
            self.write_memory(self.get_combined_values(0xFF, nn), self.registers[a_REG])
        return[step1, step2]

    def LDH_A_C(self):
        
        def step1():
            self.registers[a_REG] = self.read_memory(self.get_combined_values(0xFF, self.registers[c_REG]))

        return[step1]
    
    def LDH_C_A(self):
        
        def step1():
            self.write_memory(self.get_combined_values(0xFF,self.registers[c_REG]), self.registers[a_REG])

        return[step1]
    
    def LD_HL_SP_E(self):
        signed_offset = 0
        result = 0
        def step1():
            nonlocal signed_offset

            e8 = self.read_memory(self.program_counter)
            self.increase_program_counter()

            signed_offset = e8 if e8 < 0x80 else e8 -0x100
        def step2():
            nonlocal signed_offset, result
            result = (self.stack_pointer + signed_offset) & 0xFFFF


        def step3():
            nonlocal signed_offset, result
            self.registers[h_REG] = (result >> 8) & 0xFF
            self.registers[l_REG] = result & 0xFF
            self.set_flag(z_FLAG,0)
            self.set_flag(n_FLAG, 0)
            self.set_flag(h_FLAG, (self.stack_pointer & 0xF) + (signed_offset & 0xF) > 0xF)
            self.set_flag(c_FLAG, (self.stack_pointer & 0xFF) + (signed_offset & 0xFF) > 0xFF)
        return [step1, step2, step3]
    
    def LD_SP_HL(self):
        def step1():
            value = self.get_combined_register(h_REG,l_REG)
            value &= 0xFFFF
            self.stack_pointer = value

        def step2():
            pass
        return[step1, step2]
    
    def LD_N16_A(self):
        msb = 0
        lsb = 0
        def step1():
            nonlocal lsb
            lsb = self.read_memory(self.program_counter)
            self.increase_program_counter()
        def step2():
            nonlocal msb
            msb = self.read_memory(self.program_counter)
            self.increase_program_counter()
            
        def step3():
            nonlocal lsb, msb
            self.write_memory(self.get_combined_values(msb, lsb), self.registers[a_REG])

        return [step1, step2, step3]
    
    def LD_A_N16(self):
        msb = 0
        lsb = 0
        def step1():
            nonlocal lsb
            lsb = self.read_memory(self.program_counter)
            self.increase_program_counter()
        def step2():
            nonlocal msb
            msb = self.read_memory(self.program_counter)
            self.increase_program_counter()
            
        def step3():
            nonlocal lsb, msb
            self.registers[a_REG] = self.read_memory(self.get_combined_values(msb,lsb))
            
        return [step1, step2, step3]
    

    def LD_BC_DE_HL_SP_N16(self):
        msb = 0
        lsb = 0

        
        def step1():

            nonlocal lsb
            lsb = self.read_memory(self.program_counter)
            self.increase_program_counter()

        def step2():
            nonlocal msb, lsb
            msb = self.read_memory(self.program_counter)
            self.increase_program_counter()

        def step3():
            nonlocal msb, lsb
            if self.current_Opcode.code == 0x01:
                self.set_combined_register(b_REG, c_REG, self.get_combined_values(msb,lsb))
            if self.current_Opcode.code == 0x11:
                self.set_combined_register(d_REG, e_REG, self.get_combined_values(msb,lsb))
            if self.current_Opcode.code == 0x21:
                self.set_combined_register(h_REG, l_REG, self.get_combined_values(msb,lsb))
            if self.current_Opcode.code == 0x31:
                self.stack_pointer = self.get_combined_values(msb,lsb)


        return [step1, step2, step3]
    
    def LD_BC_A(self):
        def step1():
            self.write_memory(self.get_combined_register(b_REG,c_REG), self.registers[a_REG])
        def step2():
            pass
        return [step1, step2]

    def LD_DE_A(self):
        def step1():
            self.write_memory(self.get_combined_register(d_REG,e_REG), self.registers[a_REG])
        def step2():
            pass
        return [step1, step2]
    
    def LD_A_BC(self):
        def step1():
            self.registers[a_REG] = self.read_memory(self.get_combined_register(b_REG,c_REG))
        def step2():
            pass
        return [step1, step2]
    def LD_A_DE(self):
        def step1():
            self.registers[a_REG] = self.read_memory(self.get_combined_register(d_REG,e_REG))
        def step2():
            pass
        return [step1, step2]

    def LD_HL_N(self):
        n = 0
        def step1():
            nonlocal n
            n = self.read_memory(self.program_counter)
            self.increase_program_counter()
        def step2():
            nonlocal n
            self.write_memory(self.get_combined_register(h_REG,l_REG), n)
        return [step1, step2] 
    def LD_A_HL_MINUS(self):
        n = 0
        def step1():
            nonlocal n
            n = self.read_memory(self.get_combined_register(h_REG,l_REG))
            v =  (self.get_combined_register(h_REG, l_REG) - 1)
            v &= 0xFFFF
            self.set_combined_register(h_REG,l_REG, v)
        def step2():
            nonlocal n
            self.registers[a_REG] = n
        return [step1, step2]
    def LD_HL_MINUS_A(self):
        n = 0
        def step1():
            self.write_memory(self.get_combined_register(h_REG,l_REG), self.registers[a_REG])
            v = (self.get_combined_register(h_REG, l_REG) - 1)
            v &= 0xFFFF
            self.set_combined_register(h_REG,l_REG, v)
        def step2():
            pass
        return [step1, step2]
    def LD_A_HL_PLUS(self):
        n = 0
        def step1():
            nonlocal n
            n = self.read_memory(self.get_combined_register(h_REG,l_REG))
            v = (self.get_combined_register(h_REG, l_REG) + 1)
            v &= 0xFFFF
            self.set_combined_register(h_REG,l_REG, v)
        def step2():
            nonlocal n
            self.registers[a_REG] = n
        return [step1, step2]
    def LD_HL_PLUS_A(self):
        n = 0
        def step1():
            self.write_memory(self.get_combined_register(h_REG,l_REG), self.registers[a_REG])
            v = (self.get_combined_register(h_REG, l_REG) + 1)
            v &= 0xFFFF
            self.set_combined_register(h_REG,l_REG, v)
        def step2():
            pass
        return [step1, step2]
    
    def LD_A16_SP(self):
        msb = 0
        lsb = 0
        nn = 0
        def step1():
            nonlocal lsb
            lsb = self.read_memory(self.program_counter)
            self.increase_program_counter()
        def step2():
            nonlocal msb
            msb = self.read_memory(self.program_counter)
            self.increase_program_counter()
        def step3():
            nonlocal lsb, msb, nn
            self.write_memory(self.get_combined_values(msb,lsb), self.get_high_or_low(self.stack_pointer,"low"))
            nn = self.get_combined_values(msb,lsb) + 1
        def step4():
            nonlocal nn
            self.write_memory(nn, self.get_high_or_low(self.stack_pointer, "high"))
        def step5():
            pass
        return [step1, step2, step3, step4, step5]
    
    #endregion
    
    #--------------------------------------------------8-BIT ARITHMETIC/LOGICAL----------------------------------------------------------------------------------------------------
    
    #region 8BIT LOGIC
   
    def INC_8(self):

        def step1():
            reg = ""
            if self.current_Opcode.code == 0x04:
                reg = b_REG
            elif self.current_Opcode.code  == 0x14:
                reg = d_REG
            elif self.current_Opcode.code  == 0x24:
                reg = h_REG
            elif self.current_Opcode.code  == 0x0C:
                reg = c_REG
            elif self.current_Opcode.code == 0x1C:
                reg = e_REG
            elif self.current_Opcode.code  == 0x2C:
                reg = l_REG
            elif self.current_Opcode.code  == 0x3C:
                reg = a_REG

            result = self.registers[reg] + 1
            result &= 0xFF

            self.set_flag(h_FLAG, ((self.registers[reg] & 0xF) + 1) > 0xF)

            if result == 0:
                self.set_flag(z_FLAG, 1)
            else:
                self.set_flag(z_FLAG, 0)

            self.registers[reg] = result
            self.set_flag(n_FLAG,0)

        return [step1]

    def DEC_8(self):

        def step1():
            reg = ""
            if self.current_Opcode.code  == 0x05:
                reg = b_REG
            elif self.current_Opcode.code  == 0x15:
                reg = d_REG
            elif self.current_Opcode.code  == 0x25:
                reg = h_REG
            elif self.current_Opcode.code  == 0x0D:
                reg = c_REG
            elif self.current_Opcode.code  == 0x1D:
                reg = e_REG
            elif self.current_Opcode.code  == 0x2D:
                reg = l_REG
            elif self.current_Opcode.code  == 0x3D:
                reg = a_REG

            result = self.registers[reg] - 1
            result &= 0xFF

            self.set_flag(h_REG, (self.registers[reg] & 0xF) < (1 & 0xF))

            if result == 0:
                self.set_flag(z_FLAG, 1)
            else:
                self.set_flag(z_FLAG, 0)
            
            self.set_flag(n_FLAG,1)
            self.registers[reg] = result

        return [step1]    
    

    def ADC_8(self):
        def step1():
            
            reg_a = a_REG
            reg_b = b_REG
            HL_MEM = False
            c = 0
            n = 0
            if self.current_Opcode.code  == 0x88:
                reg_a = a_REG
                reg_b = b_REG
            elif self.current_Opcode.code  == 0x89:
                reg_a = a_REG
                reg_b = c_REG
            elif self.current_Opcode.code  == 0x8A:
                reg_a = a_REG
                reg_b = d_REG
            elif self.current_Opcode.code  == 0x8B:
                reg_a = a_REG
                reg_b = e_REG
            elif self.current_Opcode.code  == 0x8C:
                reg_a = a_REG
                reg_b = h_REG
            elif self.current_Opcode.code  == 0x8D:
                reg_a = a_REG
                reg_b = l_REG
            elif self.current_Opcode.code  == 0x8E:
                reg_a = a_REG
                n = self.read_memory(self.get_combined_register(h_REG,l_REG))
                HL_MEM = True
            elif self.current_Opcode.code  == 0x8F:
                reg_a = a_REG
                reg_b = a_REG

            if not HL_MEM:
                
                c = 1 if self.get_flag(c_FLAG) else 0


                result = self.registers[reg_a] + self.registers[reg_b] + c

                self.set_flag(c_FLAG, result > 0xFF)

                self.set_flag('h', ((self.registers[reg_a] & 0xF) + (self.registers[reg_b] & 0xF) + c) > 0xF)

                self.registers[reg_a]  = result  & 0xFF

                self.set_flag(z_FLAG, (result & 0xFF) == 0)
                self.set_flag(n_FLAG, 0)

                #IF NOT HLMEM ONLY DO 1 CYCLE
                self.step_index = len(self.current_Opcode.steps)
                


            else:

                c = 1 if self.get_flag(c_FLAG) else 0

                result = self.registers[reg_a] + n + c

                self.set_flag(c_FLAG, result > 0xFF)
                self.set_flag('h', ((self.registers[reg_a] & 0xF) + (n & 0xF) + c) > 0xF)

                self.registers[reg_a]  = result  & 0xFF

                self.set_flag(z_FLAG, (result & 0xFF) == 0)
                self.set_flag(n_FLAG, 0)

        def step2():
            pass
        return [step1, step2]
    
    def ADC_N(self):
        n = 0
        c = 0
        def step1():
            nonlocal n
            n = self.read_memory(self.program_counter)
            self.increase_program_counter()
        def step2():
            nonlocal n, c


            # Step 2: Fetch the carry bit
            carry = 1 if self.get_flag(c_FLAG) else 0

            # Step 3: Perform addition
            a = self.registers[a_REG]
            result = a + n + carry

            # Step 4: Set flags
            # Z: Set if the result is zero
            self.set_flag(z_FLAG, (result & 0xFF) == 0)

            # N: Always clear for ADC
            self.set_flag(n_FLAG, False)

            # H: Set if there is a carry from bit 3 to bit 4
            self.set_flag(h_FLAG, ((a & 0xF) + (n & 0xF) + carry) > 0xF)

            # C: Set if there is a carry from bit 7 to bit 8
            self.set_flag(c_FLAG, result > 0xFF)

            # Step 5: Store the lower 8 bits of the result in A
            self.registers[a_REG] = result & 0xFF
        return [step1, step2]
    

    #Also handles 2 cycle HL
    def OR_8(self):
        def step1():
            
            reg_a = a_REG
            reg_b = b_REG
            HL_MEM = False
            n = 0
            if self.current_Opcode.code  == 0xB0:
                reg_a = a_REG
                reg_b = b_REG
            elif self.current_Opcode.code  == 0xB1:
                reg_a = a_REG
                reg_b = c_REG
            elif self.current_Opcode.code  == 0xB2:
                reg_a = a_REG
                reg_b = d_REG
            elif self.current_Opcode.code  == 0xB3:
                reg_a = a_REG
                reg_b = e_REG
            elif self.current_Opcode.code  == 0xB4:
                reg_a = a_REG
                reg_b = h_REG
            elif self.current_Opcode.code  == 0xB5:
                reg_a = a_REG
                reg_b = l_REG
            elif self.current_Opcode.code  == 0xB6:
                reg_a = a_REG
                n = self.read_memory(self.get_combined_register(h_REG,l_REG))
                HL_MEM = True
            elif self.current_Opcode.code  == 0xB7:
                reg_a = a_REG
                reg_b = a_REG

            if not HL_MEM:
                result = self.registers[reg_a] | self.registers[reg_b]
                result &= 0xFF
                
                self.registers[a_REG] = result

                #IF NOT HLMEM ONLY DO 1 CYCLE
                self.step_index = len(self.current_Opcode.steps)
            else:
                result = self.registers[reg_a] | n
                result &= 0xFF

                self.registers[reg_a] = result

            self.set_flag(z_FLAG, result == 0)
            self.set_flag(n_FLAG, 0)
            self.set_flag(h_FLAG, 0)
            self.set_flag(c_FLAG, 0)

        def step2():
            pass
        return [step1, step2]

    def OR_A_N(self):
        n = 0
        def step1():
            nonlocal n
            n = self.read_memory(self.program_counter)
            self.increase_program_counter()
        def step2():
            nonlocal n
            result = self.registers[a_REG] | n
            result &= 0xFF
            self.registers[a_REG] = result

            self.set_flag(z_FLAG, result == 0)
            self.set_flag(n_FLAG, 0)
            self.set_flag(h_FLAG, 0)
            self.set_flag(c_FLAG, 0)

        return [step1, step2]





    #Also handles 2 cycle HL
    def XOR_8(self):
        def step1():
            
            reg_a = a_REG
            reg_b = b_REG
            HL_MEM = False
            n = 0
            if self.current_Opcode.code  == 0xA8:
                reg_a = a_REG
                reg_b = b_REG
            elif self.current_Opcode.code  == 0xA9:
                reg_a = a_REG
                reg_b = c_REG
            elif self.current_Opcode.code  == 0xAA:
                reg_a = a_REG
                reg_b = d_REG
            elif self.current_Opcode.code  == 0xAB:
                reg_a = a_REG
                reg_b = e_REG
            elif self.current_Opcode.code  == 0xAC:
                reg_a = a_REG
                reg_b = h_REG
            elif self.current_Opcode.code  == 0xAD:
                reg_a = a_REG
                reg_b = l_REG
            elif self.current_Opcode.code  == 0xAE:
                reg_a = a_REG
                n = self.read_memory(self.get_combined_register(h_REG,l_REG))
                HL_MEM = True
            elif self.current_Opcode.code  == 0xAF:
                reg_a = a_REG
                reg_b = a_REG

            if not HL_MEM:
                result = self.registers[reg_a] ^ self.registers[reg_b]
                result &= 0xFF
                
                self.registers[a_REG] = result

                #IF NOT HLMEM ONLY DO 1 CYCLE
                self.step_index = len(self.current_Opcode.steps)
            else:
                result = self.registers[reg_a] ^ n
                result &= 0xFF

                self.registers[reg_a] = result

            self.set_flag(z_FLAG, result == 0)
            self.set_flag(n_FLAG, 0)
            self.set_flag(h_FLAG, 0)
            self.set_flag(c_FLAG, 0)

        def step2():
            pass
        return [step1, step2]

    def XOR_A_N(self):
        n = 0
        def step1():
            nonlocal n
            n = self.read_memory(self.program_counter)
            self.increase_program_counter()
        def step2():
            nonlocal n
            result = self.registers[a_REG] ^ n
            result &= 0xFF
            self.registers[a_REG] = result

            self.set_flag(z_FLAG, result == 0)
            self.set_flag(n_FLAG, 0)
            self.set_flag(h_FLAG, 0)
            self.set_flag(c_FLAG, 0)

        return [step1, step2]





    #Also handles 2 cycle HL
    def AND_8(self):
        def step1():
            
            reg_a = a_REG
            reg_b = b_REG
            HL_MEM = False
            n = 0
            result = 0
            if self.current_Opcode.code  == 0xA0:
                reg_a = a_REG
                reg_b = b_REG
            elif self.current_Opcode.code  == 0xA1:
                reg_a = a_REG
                reg_b = c_REG
            elif self.current_Opcode.code  == 0xA2:
                reg_a = a_REG
                reg_b = d_REG
            elif self.current_Opcode.code  == 0xA3:
                reg_a = a_REG
                reg_b = e_REG
            elif self.current_Opcode.code  == 0xA4:
                reg_a = a_REG
                reg_b = h_REG
            elif self.current_Opcode.code  == 0xA5:
                reg_a = a_REG
                reg_b = l_REG
            elif self.current_Opcode.code  == 0xA6:
                reg_a = a_REG
                n = self.read_memory(self.get_combined_register(h_REG,l_REG))
                HL_MEM = True
            elif self.current_Opcode.code  == 0xA7:
                reg_a = a_REG
                reg_b = a_REG

            if not HL_MEM:
                result = self.registers[reg_a] & self.registers[reg_b]
                result &= 0xFF
                
                self.registers[a_REG] = result

                #IF NOT HLMEM ONLY DO 1 CYCLE
                self.step_index = len(self.current_Opcode.steps)
            else:
                result = self.registers[reg_a] & n
                result &= 0xFF

                self.registers[reg_a] = result

            
            
            self.set_flag(z_FLAG, result == 0)
            self.set_flag(n_FLAG, 0)
            self.set_flag(h_FLAG, 1)
            self.set_flag(c_FLAG, 0)

        def step2():
            pass
        return [step1, step2]

    def AND_A_N(self):
        n = 0
        def step1():
            nonlocal n
            n = self.read_memory(self.program_counter)
            self.increase_program_counter()
        def step2():
            nonlocal n
            result = self.registers[a_REG] & n
            result &= 0xFF
            self.registers[a_REG] = result

            self.set_flag(z_FLAG, result == 0)
            self.set_flag(n_FLAG, 0)
            self.set_flag(h_FLAG, 1)
            self.set_flag(c_FLAG, 0)

        return [step1, step2]

    
    #Also handles 2 cycle HL
    def ADD_8(self):
        def step1():
            
            reg_a = a_REG
            reg_b = b_REG
            HL_MEM = False
            n = 0
            if self.current_Opcode.code  == 0x80:
                reg_a = a_REG
                reg_b = b_REG
            elif self.current_Opcode.code  == 0x81:
                reg_a = a_REG
                reg_b = c_REG
            elif self.current_Opcode.code  == 0x82:
                reg_a = a_REG
                reg_b = d_REG
            elif self.current_Opcode.code  == 0x83:
                reg_a = a_REG
                reg_b = e_REG
            elif self.current_Opcode.code  == 0x84:
                reg_a = a_REG
                reg_b = h_REG
            elif self.current_Opcode.code  == 0x85:
                reg_a = a_REG
                reg_b = l_REG
            elif self.current_Opcode.code  == 0x86:
                reg_a = a_REG
                n = self.read_memory(self.get_combined_register(h_REG,l_REG))
                HL_MEM = True
            elif self.current_Opcode.code  == 0x87:
                reg_a = a_REG
                reg_b = a_REG

            if not HL_MEM:
                result = self.registers[reg_a] + self.registers[reg_b]
                result &= 0xFF
                
                self.set_flags_add_8bit(result, self.registers[reg_a],self.registers[reg_b])

                if result == 0:
                    self.set_flag(z_FLAG, 1)
                else:
                    self.set_flag(z_FLAG, 0)

                self.registers[a_REG] = result

                #IF NOT HLMEM ONLY DO 1 CYCLE
                self.step_index = len(self.current_Opcode.steps)
            else:
                result = self.registers[reg_a] + n
                result &= 0xFF

                if result == 0:
                    self.set_flag(z_FLAG, 1)
                else:
                    self.set_flag(z_FLAG, 0)

                self.set_flags_add_8bit(result, self.registers[reg_a],n)

                self.registers[a_REG] = result
            self.set_flag(n_FLAG, 0)

        def step2():
            pass
        return [step1, step2]
    
    def ADD_A_N(self):
        n = 0
        def step1():
            nonlocal n
            n = self.read_memory(self.program_counter)
            self.increase_program_counter()
        def step2():
            nonlocal n
            result = self.registers[a_REG] + n

            result &= 0xFF
            self.set_flags_add_8bit(result, self.registers[a_REG], n)
            self.registers[a_REG] = result

            if result == 0:
                self.set_flag(z_FLAG, 1)
            else:
                self.set_flag(z_FLAG, 0)

            self.set_flag(n_FLAG, 0)
        return [step1, step2]
    


    def COMP_N(self):
        n = 0
        def step1():
            nonlocal n
            n = self.read_memory(self.program_counter)
            self.increase_program_counter()
        def step2():
            nonlocal n
            result = self.registers[a_REG] - n
            result &= 0xFF
            self.set_flags_sub_8bit(result, self.registers[a_REG], n)


            if result == 0:
                self.set_flag(z_FLAG, 1)
            else:
                self.set_flag(z_FLAG, 0)

            self.set_flag(n_FLAG, 1)
        return [step1, step2]


    #Also handles 2 cycle HL
    def COMP(self):
        def step1():
            
            reg_a = a_REG
            reg_b = b_REG
            HL_MEM = False
            n = 0
            if self.current_Opcode.code  == 0xB8:
                reg_a = a_REG
                reg_b = b_REG
            elif self.current_Opcode.code  == 0xB9:
                reg_a = a_REG
                reg_b = c_REG
            elif self.current_Opcode.code  == 0xBA:
                reg_a = a_REG
                reg_b = d_REG
            elif self.current_Opcode.code  == 0xBB:
                reg_a = a_REG
                reg_b = e_REG
            elif self.current_Opcode.code  == 0xBC:
                reg_a = a_REG
                reg_b = h_REG
            elif self.current_Opcode.code  == 0xBD:
                reg_a = a_REG
                reg_b = l_REG
            elif self.current_Opcode.code  == 0xBE:
                reg_a = a_REG
                n = self.read_memory(self.get_combined_register(h_REG,l_REG))
                HL_MEM = True
            elif self.current_Opcode.code  == 0xBF:
                reg_a = a_REG
                reg_b = a_REG

            if not HL_MEM:
                result = self.registers[reg_a] - self.registers[reg_b]
                result &= 0xFF
                
                self.set_flags_sub_8bit(result, self.registers[reg_a],self.registers[reg_b])


                #IF NOT [HL] MEM ONLY DO 1 CYCLE
                self.step_index = len(self.current_Opcode.steps)
            else:
                result = self.registers[reg_a] - n
                result &= 0xFF
                
                self.set_flags_sub_8bit(result, self.registers[reg_a],n)

            if result == 0:
                self.set_flag(z_FLAG, 1)
            else:
                self.set_flag(z_FLAG, 0)
            self.set_flag(n_FLAG, 1)

        def step2():
            pass
        return [step1, step2]







    def SUB_A_N(self):
        n = 0
        def step1():
            nonlocal n
            n = self.read_memory(self.program_counter)
            self.increase_program_counter()
        def step2():
            nonlocal n
            result = self.registers[a_REG] - n
            result &= 0xFF
            self.set_flags_sub_8bit(result, self.registers[a_REG], n)
            self.registers[a_REG] = result

            if result == 0:
                self.set_flag(z_FLAG, 1)
            else:
                self.set_flag(z_FLAG, 0)

            self.set_flag(n_FLAG, 1)
        return [step1, step2]


    #Also handles 2 cycle HL
    def SUB_8(self):
        def step1():
            
            reg_a = a_REG
            reg_b = b_REG
            HL_MEM = False
            n = 0
            if self.current_Opcode.code  == 0x90:
                reg_a = a_REG
                reg_b = b_REG
            elif self.current_Opcode.code  == 0x91:
                reg_a = a_REG
                reg_b = c_REG
            elif self.current_Opcode.code  == 0x92:
                reg_a = a_REG
                reg_b = d_REG
            elif self.current_Opcode.code  == 0x93:
                reg_a = a_REG
                reg_b = e_REG
            elif self.current_Opcode.code  == 0x94:
                reg_a = a_REG
                reg_b = h_REG
            elif self.current_Opcode.code  == 0x95:
                reg_a = a_REG
                reg_b = l_REG
            elif self.current_Opcode.code  == 0x96:
                reg_a = a_REG
                n = self.read_memory(self.get_combined_register(h_REG,l_REG))
                HL_MEM = True
            elif self.current_Opcode.code  == 0x97:
                reg_a = a_REG
                reg_b = a_REG

            if not HL_MEM:
                result = self.registers[reg_a] - self.registers[reg_b]
                result &= 0xFF
                
                self.set_flags_sub_8bit(result, self.registers[reg_a],self.registers[reg_b])
                self.registers[a_REG] = result

                #IF NOT [HL] MEM ONLY DO 1 CYCLE
                self.step_index = len(self.current_Opcode.steps)
            else:
                result = self.registers[reg_a] - n
                result &= 0xFF
                
                self.set_flags_sub_8bit(result, self.registers[reg_a],n)
                self.registers[a_REG] = result

            if result == 0:
                self.set_flag(z_FLAG, 1)
            else:
                self.set_flag(z_FLAG, 0)

            self.set_flag(n_FLAG, 1)

        def step2():
            pass
        return [step1, step2]


    #Also handles 2 cycle HL
    def SBC(self):
        def step1():
            
            reg_a = a_REG
            reg_b = b_REG
            HL_MEM = False
            n = 0
            c = 0
            result = 0
            if self.current_Opcode.code  == 0x98:
                reg_a = a_REG
                reg_b = b_REG
            elif self.current_Opcode.code  == 0x99:
                reg_a = a_REG
                reg_b = c_REG
            elif self.current_Opcode.code  == 0x9A:
                reg_a = a_REG
                reg_b = d_REG
            elif self.current_Opcode.code  == 0x9B:
                reg_a = a_REG
                reg_b = e_REG
            elif self.current_Opcode.code  == 0x9C:
                reg_a = a_REG
                reg_b = h_REG
            elif self.current_Opcode.code  == 0x9D:
                reg_a = a_REG
                reg_b = l_REG
            elif self.current_Opcode.code  == 0x9E:
                reg_a = a_REG
                n = self.read_memory(self.get_combined_register(h_REG,l_REG))
                HL_MEM = True
            elif self.current_Opcode.code  == 0x9F:
                reg_a = a_REG
                reg_b = a_REG

            if not HL_MEM:


                c = 1 if self.get_flag(c_FLAG) else 0

                result = self.registers[reg_a] - self.registers[reg_b] - c

                # Carry flag: Set if there is a borrow (i.e., the result is less than 0)
                self.set_flag(c_FLAG, (self.registers[reg_a] - self.registers[reg_b] - c) < 0)

                # Half-carry flag: Set if there is a borrow from bit 4 (lower nibble)
                self.set_flag('h', ((self.registers[reg_a] & 0xF) - (self.registers[reg_b] & 0xF) - c) < 0)

                self.registers[reg_a]  = result  & 0xFF

                self.set_flag(z_FLAG, (result & 0xFF) == 0)
                self.set_flag(n_FLAG, 1)

                #IF NOT HLMEM ONLY DO 1 CYCLE
                self.step_index = len(self.current_Opcode.steps)
            else:

                c = 1 if self.get_flag(c_FLAG) else 0

                result = self.registers[reg_a] - n - c

                # Carry flag: Set if there is a borrow (i.e., the result is less than 0)
                self.set_flag(c_FLAG, (self.registers[reg_a] - n - c) < 0)

                # Half-carry flag: Set if there is a borrow from bit 4 (lower nibble)
                self.set_flag('h', ((self.registers[reg_a] & 0xF) - (n & 0xF) - c) < 0)

                self.registers[reg_a]  = result  & 0xFF

                self.set_flag(z_FLAG, (result & 0xFF) == 0)
                self.set_flag(n_FLAG, 1)


        def step2():
            pass
        return [step1, step2]


    def SBC_A_N(self):
        n = 0
        c = 0
        def step1():
            nonlocal n
            n = self.read_memory(self.program_counter)
            self.increase_program_counter()
        def step2():
            nonlocal n, c
            # Step 2: Fetch the carry bit
            carry = 1 if self.get_flag(c_FLAG) else 0

            # Step 3: Perform subtraction with carry
            a = self.registers[a_REG]
            result = a - n - carry

            # Step 4: Set flags
            # Z: Set if the result is zero
            self.set_flag(z_FLAG, (result & 0xFF) == 0)

            # N: Always set for SBC
            self.set_flag(n_FLAG, True)

            # H: Set if borrowing occurs from bit 4
            self.set_flag(h_FLAG, ((a & 0xF) - (n & 0xF) - carry) < 0)

            # C: Set if borrowing occurs from bit 7/8
            self.set_flag(c_FLAG, result < 0)

            # Step 5: Store the lower 8 bits of the result in A
            self.registers[a_REG] = result & 0xFF

        return [step1, step2]

    #endregion


    #--------------------------------------------------16-BIT ARITHMETIC------------------------------------------------------------------------------------------------------

    #region 16 BIT ARITHMETIC
    
    def ADD_16(self):
        reg_a = "a"
        reg_b = "b"
        reg_c = "c"
        reg_d = "d"
        sp = False
        def step1():
            nonlocal reg_a, reg_b, reg_c, reg_d, sp

            if self.current_Opcode.code  == 0x09:
                reg_a = h_REG
                reg_b = l_REG
                reg_c = b_REG
                reg_d = c_REG
            elif self.current_Opcode.code  == 0x19:
                reg_a = h_REG
                reg_b = l_REG
                reg_c = d_REG
                reg_d = e_REG
            elif self.current_Opcode.code  == 0x29:
                reg_a = h_REG
                reg_b = l_REG
                reg_c = h_REG
                reg_d = l_REG
            elif self.current_Opcode.code  == 0x39:
                reg_a = h_REG
                reg_b = l_REG
                sp = True

        def step2():
            nonlocal reg_a, reg_b, reg_c, reg_d, sp
            if not sp:
                value_1 = self.get_combined_register(reg_a, reg_b)
                value_2 = self.get_combined_register(reg_c, reg_d)

                result = value_1 + value_2
                result &= 0xFFFF
                self.set_flags_add_16bit(result, value_1, value_2)
                self.set_combined_register(reg_a, reg_b,result)

            else:
                result = self.stack_pointer + self.get_combined_register(h_REG, l_REG)
                result &= 0xFFFF
                self.set_flags_add_16bit(result, self.stack_pointer, self.get_combined_register(h_REG,l_REG))
                self.set_combined_register(h_REG,l_REG,result)


            self.set_flag(n_FLAG, 0)

        return [step1, step2]
    
    def INC_16(self):
        def step1():
            reg_a = ""
            reg_b = ""
            stack = False
            result = 0
            if self.current_Opcode.code  == 0x03:
                reg_a = b_REG
                reg_b = c_REG
            elif self.current_Opcode.code  == 0x13:
                reg_a = d_REG
                reg_b = e_REG
            elif self.current_Opcode.code  == 0x23:
                reg_a = h_REG
                reg_b = l_REG
            elif self.current_Opcode.code  == 0x33:
                #STACK POINTER
                stack = True
            if stack == False:
                result = self.get_combined_register(reg_a, reg_b) + 1
                result &= 0xFFFF
                self.set_combined_register(reg_a,reg_b, result)
            else:
                result = self.stack_pointer + 1
                result &= 0xFFFF
                self.stack_pointer = result       

        def step2():
            pass
        return [step1, step2]
    
    def DEC_16(self):
        def step1():
            
            reg_a = ""
            reg_b = ""
            stack = False
            result = 0
            if self.current_Opcode.code  == 0x0B:
                reg_a = b_REG
                reg_b = c_REG
            elif self.current_Opcode.code  == 0x1B:
                reg_a = d_REG
                reg_b = e_REG
            elif self.current_Opcode.code  == 0x2B:
                reg_a = h_REG
                reg_b = l_REG
            elif self.current_Opcode.code  == 0x3B:
                #STACK POINTER
                stack = True
            if stack == False:
                combined = self.get_combined_register(reg_a, reg_b)       
                result = (combined - 1) & 0xFFFF
                self.set_combined_register(reg_a, reg_b, result)
            else:
                self.stack_pointer = (self.stack_pointer - 1) & 0xFFFF      

        def step2():
            pass
        return [step1, step2]

    def INC_HL(self):
        n = 0
        def step1():
            nonlocal n
            n = self.read_memory(self.get_combined_register(h_REG,l_REG))
        def step2():
            nonlocal n
            result = n + 1
            result &= 0xFF

            self.set_flag(h_FLAG, ((n & 0xF) + (1 & 0xF)) > 0xF)

            if result == 0:
                self.set_flag(z_FLAG, 1)
            else:
                self.set_flag(z_FLAG, 0)
            
            self.write_memory(self.get_combined_register(h_REG,l_REG), result)
            self.set_flag(n_FLAG,0)
        def step3():
            pass
        return [step1, step2, step3]

    def DEC_HL(self):
        n = 0
        def step1():
            nonlocal n
            n = self.read_memory(self.get_combined_register(h_REG,l_REG))
        def step2():
            nonlocal n
            result = n - 1
            result &= 0xFF

            self.set_flag(h_FLAG, ((n & 0xF) - (1 & 0xF)) < 0)

            if result == 0:
                self.set_flag(z_FLAG, 1)
            else:
                self.set_flag(z_FLAG, 0)
            
            self.write_memory(self.get_combined_register(h_REG,l_REG), result)
            self.set_flag(n_FLAG,1)
        def step3():
            pass
        return [step1, step2, step3]


    def CB(self):
        def step1():
            pass
        return[step1]
    
    #endregion


    #--------------------------------------------------BIT OPERATIONS------------------------------------------------------------------------------------------------------------

    #region BIT OPS

    def RLC(self):

        reg_value = 0
        reg = ""
        hl = False
        def step1():
            nonlocal reg_value, reg, hl

            if self.current_Opcode.code == 0x00:
                reg = b_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x01:
                reg = c_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x02:
                reg = d_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x03:
                reg = e_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x04:
                reg = h_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x05:
                reg = l_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x06:
                hl = True
                reg_value = self.read_memory(self.get_combined_register(h_REG,l_REG))
            elif self.current_Opcode.code == 0x07:
                reg = a_REG
                reg_value = self.registers[reg]


        def step2():
            nonlocal reg_value, reg, hl

            # Extract the MSB
            msb = (reg_value & 0x80) >> 7  # Get bit 7

            if not hl:
                # Rotate the register left
                reg_value = ((reg_value << 1) | msb) & 0xFF  # Keep it 8 bits
                self.registers[reg] = reg_value

                #End after 2 Cycles
                self.step_index = len(self.current_Opcode.steps)
            else:
                reg_value =  ((reg_value << 1) | msb) & 0xFF
                self.write_memory(self.get_combined_register(h_REG,l_REG),reg_value)

            # Set the carry flag to the MSB
            self.set_flag(c_FLAG, msb)

            # Update the Zero flag
            self.set_flag(z_FLAG, reg_value == 0)

            # Reset N and H flags
            self.set_flag(n_FLAG, 0)
            self.set_flag(h_FLAG, 0)


        def step3():
            pass
        def step4():
            pass

        return [step1, step2, step3, step4]

    def RRC(self):

        reg_value = 0
        reg = ""
        hl = False
        def step1():
            nonlocal reg_value, reg, hl

            if self.current_Opcode.code == 0x08:
                reg = b_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x09:
                reg = c_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x0A:
                reg = d_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x0B:
                reg = e_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x0C:
                reg = h_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x0D:
                reg = l_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x0E:
                hl = True
                reg_value = self.read_memory(self.get_combined_register(h_REG,l_REG))
            elif self.current_Opcode.code == 0x0F:
                reg = a_REG
                reg_value = self.registers[reg]


        def step2():
            nonlocal reg_value, reg, hl

            lsb = reg_value & 0x01  # Get bit 0

            if not hl:
                # Rotate the register left
                reg_value= ((self.registers[reg] >> 1) | (lsb << 7)) & 0xFF
                self.registers[reg] = reg_value
                #End after 2 Cycles
                self.step_index = len(self.current_Opcode.steps)
            else:
                reg_value = ((reg_value >> 1) | (lsb << 7)) & 0xFF
                self.write_memory(self.get_combined_register(h_REG,l_REG), reg_value)

            # Set the carry flag to the previous LSB
            self.set_flag(c_FLAG, lsb)

            # Update the Zero flag
            self.set_flag(z_FLAG, reg_value == 0)

            # Reset N and H flags
            self.set_flag(n_FLAG, 0)
            self.set_flag(h_FLAG, 0)
            
        def step3():
            pass
        def step4():
            pass

        return [step1, step2, step3, step4]


    def RL(self):

        reg_value = 0
        reg = ""
        hl = False
        def step1():
            nonlocal reg_value, reg, hl

            if self.current_Opcode.code == 0x10:
                reg = b_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x11:
                reg = c_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x12:
                reg = d_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x13:
                reg = e_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x14:
                reg = h_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x15:
                reg = l_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x16:
                hl = True
                reg_value = self.read_memory(self.get_combined_register(h_REG,l_REG))
            elif self.current_Opcode.code == 0x17:
                reg = a_REG
                reg_value = self.registers[reg]


        def step2():
            nonlocal reg_value, reg, hl

            # Extract the MSB
            msb = (reg_value & 0x80) >> 7  # Get bit 7

            # Rotate left through the carry flag
            carry = self.get_flag(c_FLAG)  # Current carry flag

            if not hl:
                # Rotate the register left
                reg_value = ((self.registers[reg] << 1) | carry) & 0xFF 
                self.registers[reg] = reg_value
                #End after 2 Cycles
                self.step_index = len(self.current_Opcode.steps)
            else:
                reg_value = ((reg_value << 1) | carry) & 0xFF
                self.write_memory(self.get_combined_register(h_REG,l_REG),  reg_value)

            # Set the carry flag to the previous MSB
            self.set_flag(c_FLAG, msb)

            # Update the Zero flag
            self.set_flag(z_FLAG, reg_value  == 0)

            # Reset N and H flags
            self.set_flag(n_FLAG, 0)
            self.set_flag(h_FLAG, 0)
            
        def step3():
            pass
        def step4():
            pass

        return [step1, step2, step3, step4]


    def RR(self):

        reg_value = 0
        reg = ""
        hl = False
        def step1():
            nonlocal reg_value, reg, hl

            if self.current_Opcode.code == 0x18:
                reg = b_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x19:
                reg = c_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x1A:
                reg = d_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x1B:
                reg = e_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x1C:
                reg = h_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x1D:
                reg = l_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x1E:
                hl = True
                reg_value = self.read_memory(self.get_combined_register(h_REG,l_REG))
            elif self.current_Opcode.code == 0x1F:
                reg = a_REG
                reg_value = self.registers[reg]


        def step2():
            nonlocal reg_value, reg, hl

            # Extract the LSB
            lsb = reg_value & 0x01  # Get bit 0

            # Rotate right through the carry flag
            carry = self.get_flag(c_FLAG)  # Current carry flag
            if not hl:
                # Rotate the register left
                reg_value = ((reg_value >> 1) | (carry << 7))
                reg_value &= 0xFF
                self.registers[reg] = reg_value
                #End after 2 Cycles
                self.step_index = len(self.current_Opcode.steps)
            else:
                reg_value =  ((reg_value >> 1) | (carry << 7))
                reg_value &= 0xFF
                self.write_memory(self.get_combined_register(h_REG,l_REG),  reg_value)

            # Set the carry flag to the previous LSB
            self.set_flag(c_FLAG, lsb)

            # Update the Zero flag
            self.set_flag(z_FLAG, reg_value == 0)

            # Reset N and H flags
            self.set_flag(n_FLAG, 0)
            self.set_flag(h_FLAG, 0)
                    
        def step3():
            pass
        def step4():
            pass

        return [step1, step2, step3, step4]
    


    def SLA(self):

        reg_value = 0
        reg = ""
        hl = False
        def step1():
            nonlocal reg_value, reg, hl

            if self.current_Opcode.code == 0x20:
                reg = b_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x21:
                reg = c_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x22:
                reg = d_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x23:
                reg = e_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x24:
                reg = h_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x25:
                reg = l_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x26:
                hl = True
                reg_value = self.read_memory(self.get_combined_register(h_REG,l_REG))
            elif self.current_Opcode.code == 0x27:
                reg = a_REG
                reg_value = self.registers[reg]


        def step2():
            nonlocal reg_value, reg, hl

            msb = (reg_value & 0x80) >> 7 
            if not hl:
                # Rotate the register left
                reg_value = (self.registers[reg] << 1) & 0xFF
                self.registers[reg] = reg_value
                #End after 2 Cycles
                self.step_index = len(self.current_Opcode.steps)
            else:
                reg_value = (reg_value << 1) & 0xFF
                self.write_memory(self.get_combined_register(h_REG,l_REG), reg_value)

            # Set the carry flag to the previous MSB
            self.set_flag(c_FLAG, msb)

            # Update the Zero flag
            self.set_flag(z_FLAG, reg_value == 0)

            # Reset N and H flags
            self.set_flag(n_FLAG, 0)
            self.set_flag(h_FLAG, 0)
        def step3():
            pass
        def step4():
            pass

        return [step1, step2, step3, step4]
    
    def SRA(self):

        reg_value = 0
        reg = ""
        hl = False
        def step1():
            nonlocal reg_value, reg, hl

            if self.current_Opcode.code == 0x28:
                reg = b_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x29:
                reg = c_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x2A:
                reg = d_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x2B:
                reg = e_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x2C:
                reg = h_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x2D:
                reg = l_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x2E:
                hl = True
                reg_value = self.read_memory(self.get_combined_register(h_REG,l_REG))
            elif self.current_Opcode.code == 0x2F:
                reg = a_REG
                reg_value = self.registers[reg]


        def step2():
            nonlocal reg_value, reg, hl

            lsb = reg_value & 0x01  # Get bit 0

            # Preserve the MSB and perform the shift
            msb = reg_value & 0x80  # Preserve bit 7
            if not hl:
                # Rotate the register left
                reg_value = (reg_value >> 1) | msb
                self.registers[reg] = reg_value
                #End after 2 Cycles
                self.step_index = len(self.current_Opcode.steps)
            else:
                reg_value = (reg_value >> 1) | msb
                self.write_memory(self.get_combined_register(h_REG,l_REG), reg_value)
                


            # Set the carry flag to the previous LSB
            self.set_flag(c_FLAG, lsb)

            # Update the Zero flag
            self.set_flag(z_FLAG, reg_value == 0)

            # Reset N and H flags
            self.set_flag(n_FLAG, 0)
            self.set_flag(h_FLAG, 0)


        def step3():
            pass
        def step4():
            pass

        return [step1, step2, step3, step4]

    def SRL(self):

        reg_value = 0
        reg = ""
        hl = False
        def step1():
            nonlocal reg_value, reg, hl

            if self.current_Opcode.code == 0x38:
                reg = b_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x39:
                reg = c_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x3A:
                reg = d_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x3B:
                reg = e_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x3C:
                reg = h_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x3D:
                reg = l_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x3E:
                hl = True
                reg_value = self.read_memory(self.get_combined_register(h_REG,l_REG))
            elif self.current_Opcode.code == 0x3F:
                reg = a_REG
                reg_value = self.registers[reg]


        def step2():
            nonlocal reg_value, reg, hl

            # Extract the LSB
            lsb = reg_value & 0x01  # Get bit 0

            if not hl:
                # Rotate the register left
                reg_value = (reg_value >> 1) & 0x7F 
                self.registers[reg] = reg_value
                #End after 2 Cycles
                self.step_index = len(self.current_Opcode.steps)
            else:
                reg_value = (reg_value >> 1) & 0x7F
                self.write_memory(self.get_combined_register(h_REG,l_REG), reg_value )
                



            # Set the carry flag to the previous LSB
            self.set_flag(c_FLAG, lsb)

            # Update the Zero flag
            self.set_flag(z_FLAG, reg_value == 0)

            # Reset N and H flags
            self.set_flag(n_FLAG, 0)
            self.set_flag(h_FLAG, 0)


        def step3():
            pass
        def step4():
            pass

        return [step1, step2, step3, step4]

    def SWAP(self):

        reg_value = 0
        reg = ""
        hl = False
        def step1():
            nonlocal reg_value, reg, hl

            if self.current_Opcode.code == 0x30:
                reg = b_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x31:
                reg = c_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x32:
                reg = d_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x33:
                reg = e_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x34:
                reg = h_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x35:
                reg = l_REG
                reg_value = self.registers[reg]
            elif self.current_Opcode.code == 0x36:
                hl = True
                reg_value = self.read_memory(self.get_combined_register(h_REG,l_REG))
            elif self.current_Opcode.code == 0x37:
                reg = a_REG
                reg_value = self.registers[reg]


        def step2():
            nonlocal reg_value, reg, hl



            if not hl:
                # Rotate the register left
                reg_value = ((reg_value & 0xF0) >> 4) | ((reg_value & 0x0F) << 4)
                self.registers[reg] = reg_value
                #End after 2 Cycles
                self.step_index = len(self.current_Opcode.steps)
            else:
                reg_value = ((reg_value & 0xF0) >> 4) | ((reg_value & 0x0F) << 4)
                self.write_memory(self.get_combined_register(h_REG,l_REG), reg_value)
                


            # Update the Zero flag
            self.set_flag(z_FLAG, reg_value == 0)

            # Reset N, H, and CY flags
            self.set_flag(n_FLAG, 0)
            self.set_flag(h_FLAG, 0)
            self.set_flag(c_FLAG, 0)


        def step3():
            pass
        def step4():
            pass

        return [step1, step2, step3, step4]



    def RRA(self):
        def step1():
            lsb = self.registers[a_REG] & 0x01  # Extract bit 0
            carry = self.get_flag(c_FLAG)  # Current carry flag
            self.registers[a_REG] = ((self.registers[a_REG] >> 1) | (carry << 7)) & 0xFF  # Rotate right through carry
            self.set_flag(c_FLAG, lsb)  # Set CY to previous LSB
            self.set_flag(n_FLAG, 0)  # Reset N
            self.set_flag(h_FLAG, 0)  # Reset H
            self.set_flag(z_FLAG, 0)
        return [step1]


    def RRCA(self):
        def step1():
            lsb = self.registers[a_REG] & 0x01  # Extract bit 0
            self.registers[a_REG] = ((self.registers[a_REG] >> 1) | (lsb << 7)) & 0xFF  # Rotate right circular
            self.set_flag(c_FLAG, lsb)  # Set CY to previous LSB
            self.set_flag(n_FLAG, 0)  # Reset N
            self.set_flag(h_FLAG, 0)  # Reset H
            self.set_flag(z_FLAG, 0) # reset 0
        return [step1]

    def RLA(self):
        def step1():
            msb = (self.registers[a_REG] & 0x80) >> 7  # Extract bit 7
            carry = self.get_flag(c_FLAG)  # Current carry flag
            self.registers[a_REG] = ((self.registers[a_REG] << 1) | carry) & 0xFF  # Rotate left through carry
            self.set_flag(c_FLAG, msb)  # Set CY to previous MSB
            self.set_flag(n_FLAG, 0)  # Reset N
            self.set_flag(h_FLAG, 0)  # Reset H
            self.set_flag(z_FLAG, 0) # reset 0
        return [step1]

    def RLCA(self):
        def step1():
            msb = (self.registers[a_REG] & 0x80) >> 7  # Extract bit 7
            self.registers[a_REG] = ((self.registers[a_REG] << 1) | msb) & 0xFF  # Rotate left circular
            self.set_flag(c_FLAG, msb)  # Set CY to previous MSB
            self.set_flag(n_FLAG, 0)  # Reset N
            self.set_flag(h_FLAG, 0)  # Reset H
            self.set_flag(z_FLAG, 0) # reset 0
        return [step1]
    #endregion


    def ADD_SP_E(self):
        def step1():
            # Fetch the 8-bit signed immediate value
            d8 = self.read_memory(self.program_counter)
            self.increase_program_counter()

            # Sign-extend d8 (convert to signed 16-bit value)
            if d8 > 0x7F:
                d8 -= 0x100  # For signed extension (convert to negative)

            # Add d8 to SP
            original_sp = self.stack_pointer
            result = original_sp + d8

            # Set the Carry flag if the result exceeds the 16-bit boundary
            carry = ((original_sp & 0xFF) + (d8 & 0xFF)) > 0xFF
            self.set_flag(c_FLAG, carry)
            #self.set_flags_add_16bit(result, original_sp, d8)

            #self.set_flag('c', (original_sp + d8) > 0xFFFF)
            # # Set or clear the Carry flag based on the result
            # #self.set_flag(c_FLAG, result < 0x10000)
            # self.set_flag('c', original_sp < d8)

            # # Set the Half-Carry flag if there is a carry from bit 3 to bit 4
            # # This is determined by checking if the lower nibble of the sum had a carry
            self.set_flag(h_FLAG, ((original_sp & 0xF) + (d8 & 0xF)) > 0xF)

            # No effect on Zero, Negative flags
            self.set_flag(z_FLAG, False)
            self.set_flag(n_FLAG, False)

            # Update the SP with the result of the addition
            self.stack_pointer = result & 0xFFFF 
            

        def step2():
            pass
        def step3():
            pass
        def step4():
            pass
        return[step1, step2, step3, step4]
     #-------------------------------------------------BIT SHIFT & Rotate OPERATIONS--------------------------------------------------------------------------------------------
    
    #region BIT SHIFT

    
    def BIT(self, bit, reg):
        def step1():
            result = (self.registers[reg] & (1 << bit)) == 0
            # Update flags
            self.set_flag(z_FLAG, result)  # Set Z if the bit is 0
            self.set_flag(n_FLAG, 0)       # Reset N
            self.set_flag(h_FLAG, 1)       # Set H
        def step2():
            pass
        
        return [step1, step2]

    def RES(self, bit, reg):
        def step1():
            # Clear the specified bit
            self.registers[reg] &= ~(1 << bit)
        def step2():
            pass
        return [step1, step2]

        
    def SET(self, bit, reg):
        def step1():
            # Set the specified bit
            self.registers[reg] |= (1 << bit)
        def step2():
            pass
        return [step1, step2]  

    def BIT_HL(self, bit):
        def step1():
            result = (self.read_memory(self.get_combined_register(h_REG,l_REG)) & (1 << bit)) == 0
            # Update flags
            self.set_flag(z_FLAG, result)  # Set Z if the bit is 0
            self.set_flag(n_FLAG, 0)       # Reset N
            self.set_flag(h_FLAG, 1)       # Set H
        def step2():
            pass
        def step3():
            pass
        return [step1, step2, step3]

    def RES_HL(self, bit):
        def step1():
            # Clear the specified bit
            n = self.read_memory(self.get_combined_register(h_REG,l_REG))
            n &= ~(1 << bit)
            self.write_memory(self.get_combined_register(h_REG,l_REG), n)
        def step2():
            pass
        def step3():
            pass
        def step4():
            pass
        return [step1, step2, step3, step4]

        
    def SET_HL(self, bit):
        def step1():
            # Set the specified bit

            n = self.read_memory(self.get_combined_register(h_REG,l_REG))
            n |= (1 << bit)
            self.write_memory(self.get_combined_register(h_REG,l_REG), n)
        def step2():
            pass
        def step3():
            pass
        def step4():
            pass
        return [step1, step2, step3, step4]

    #endregion
  
  

    #region OPCODE LIST

    def initialize_opcodes(self):
        #opcode class -- code, name, length, cycles, steps
        #INHERENT 1 CYCLE LOAD TIME


        #UNIMPLEMENTED / GAMEBOY DOES NOT USE
        for opcode in [0xD3, 0xDB, 0xDD, 0xE3, 0xE4, 0xEB, 0xEC, 0xED, 0xF4, 0xFC, 0xFD]:
            self.opcode_table[opcode] = Opcode(opcode, "UNIMPLEMENTED - NOP", 1, 1, self.NOP())

        #MISC~SYSTEM
        self.opcode_table[0x07] = Opcode(0x07, "RLCA", 1, 1, self.RLCA())
        self.opcode_table[0x0F] = Opcode(0x0F, "RRCA", 1, 1, self.RRCA())
        self.opcode_table[0x17] = Opcode(0x17, "RLA", 1, 1, self.RLA())
        self.opcode_table[0x1F] = Opcode(0x1F, "RRA", 1, 1, self.RRA())
        self.opcode_table[0x00] = Opcode(0x00, "NOP", 1, 1, self.NOP())
        self.opcode_table[0x3F] = Opcode(0x3F, "CCF", 1, 1, self.CCF())
        self.opcode_table[0x2F] = Opcode(0x2F, "CPL", 1, 1, self.CPL())
        self.opcode_table[0x27] = Opcode(0x27, "DAA", 1, 1, self.DAA())
        self.opcode_table[0xF3] = Opcode(0xF3, "DI", 1, 1, self.DI())
        self.opcode_table[0xFB] = Opcode(0xFB, "EI", 1, 1, self.EI())
        self.opcode_table[0x76] = Opcode(0x76, "HALT", 1, 1, self.HALT())
        self.opcode_table[0x37] = Opcode(0x37, "SCF", 1, 1, self.SCF())
        self.opcode_table[0x10] = Opcode(0x10, "STOP", 2, 1, self.STOP())
        self.opcode_table[0xCB] = Opcode(0xCB, "CB", 1, 1, self.CB())

        # 8-BIT ARITHMETIC/LOGICAL
        # 16-BIT ARITHMETIC
        # ROTATES, SHIFTS AND BIT OPERATIONS
        # CONTROL FLOW
        self.opcode_table[0xCD] = Opcode(0xCD, "CALL", 3, 6,self.CALL())
        self.opcode_table[0xC4] = Opcode(0xC4, "CALL_NZ", 3, 6, self.CALL_CC())
        self.opcode_table[0xD4] = Opcode(0xD4, "CALL_NC", 3, 6, self.CALL_CC())
        self.opcode_table[0xCC] = Opcode(0xCC, "CALL_Z", 3, 6, self.CALL_CC())
        self.opcode_table[0xDC] = Opcode(0xDC, "CALL_C", 3, 6, self.CALL_CC())
        self.opcode_table[0xE9] = Opcode(0xE9, "JP HL", 1, 1, self.JP_HL())
        self.opcode_table[0xC3] = Opcode(0xC3, "JP", 3, 4, self.JP())
        self.opcode_table[0xC2] = Opcode(0xC2, "JP_NZ", 3, 4, self.JP_CC())
        self.opcode_table[0xD2] = Opcode(0xD2, "JP_NC", 3, 4, self.JP_CC())
        self.opcode_table[0xCA] = Opcode(0xCA, "JP_Z", 3, 4, self.JP_CC())
        self.opcode_table[0xDA] = Opcode(0xDA, "JP_C", 3, 4, self.JP_CC())
        self.opcode_table[0x18] = Opcode(0x18, "JR", 2, 3, self.JR())
        self.opcode_table[0x20] = Opcode(0x20, "JR NZ", 2, 3, self.JR_CC())
        self.opcode_table[0x30] = Opcode(0x30, "JR NC", 2, 3, self.JR_CC())
        self.opcode_table[0x28] = Opcode(0x28, "JR Z", 2, 3, self.JR_CC())
        self.opcode_table[0x38] = Opcode(0x38, "JR C", 2, 3, self.JR_CC())
        self.opcode_table[0xC9] = Opcode(0xC9, "RET", 1, 4, self.RET())
        self.opcode_table[0xC0] = Opcode(0xc0, "RET_CC_NZ", 1, 4, self.RET_CC())
        self.opcode_table[0xD0] = Opcode(0xd0, "RET_CC_NC", 1, 4, self.RET_CC())
        self.opcode_table[0xC8] = Opcode(0xc8, "RET_CC_Z", 1, 4, self.RET_CC())
        self.opcode_table[0xD8] = Opcode(0xD8, "RET_CC_C", 1, 4, self.RET_CC())
        self.opcode_table[0xD9] = Opcode(0xD9, "RET_I", 1, 3, self.RET_I())

        for opcode in [0xD3, 0xDB, 0xDD, 0xE3, 0xE4, 0xEB, 0xEC, 0xED, 0xF4, 0xFC, 0xFD]:
            self.opcode_table[opcode] = Opcode(opcode, "UNIMPLEMENTED - NOP", 1, 1, self.NOP())

        self.opcode_table[0xC7] = Opcode(0xC7, "RST 00H", 1, 4, self.RST(0x0000))
        self.opcode_table[0xCF] = Opcode(0xCF, "RST 08H", 1, 4, self.RST(0x0008))
        self.opcode_table[0xD7] = Opcode(0xD7, "RST 10H", 1, 4, self.RST(0x0010))
        self.opcode_table[0xDF] = Opcode(0xDF, "RST 18H", 1, 4, self.RST(0x0018))
        self.opcode_table[0xE7] = Opcode(0xE7, "RST 20H", 1, 4, self.RST(0x0020))
        self.opcode_table[0xEF] = Opcode(0xEF, "RST 28H", 1, 4, self.RST(0x0028))
        self.opcode_table[0xF7] = Opcode(0xF7, "RST 30H", 1, 4, self.RST(0x0030))
        self.opcode_table[0xFF] = Opcode(0xFF, "RST 38H", 1, 4, self.RST(0x0038))
        #STACK OPERATIONS
        self.opcode_table[0xC1] = Opcode(0xC1, "POP BC", 1, 3, self.POP())
        self.opcode_table[0xD1] = Opcode(0xD1, "POP DE", 1, 3, self.POP())
        self.opcode_table[0xE1] = Opcode(0xE1, "POP HL", 1, 3, self.POP())
        self.opcode_table[0xF1] = Opcode(0xF1, "POP AF", 1, 3, self.POP())
        self.opcode_table[0xC5] = Opcode(0xC5, "PUSH BC", 1, 4, self.PUSH())
        self.opcode_table[0xD5] = Opcode(0xD5, "PUSH DE", 1, 4, self.PUSH())
        self.opcode_table[0xE5] = Opcode(0xE5, "PUSH HL", 1, 4, self.PUSH())
        self.opcode_table[0xF5] = Opcode(0xF5, "PUSH AF", 1, 4, self.PUSH())


        # 8-BIT LOADS
        # LD r, r
        self.opcode_table[0x40] = Opcode(0x40, "LD B, B", 1, 4, self.LD())
        self.opcode_table[0x41] = Opcode(0x41, "LD B, C", 1, 4, self.LD())
        self.opcode_table[0x42] = Opcode(0x42, "LD B, D", 1, 4, self.LD())
        self.opcode_table[0x43] = Opcode(0x43, "LD B, E", 1, 4, self.LD())
        self.opcode_table[0x44] = Opcode(0x44, "LD B, H", 1, 4, self.LD())
        self.opcode_table[0x45] = Opcode(0x45, "LD B, L", 1, 4, self.LD())
        self.opcode_table[0x46] = Opcode(0x46, "LD B, (HL)", 1, 8, self.LD_R_HL())
        self.opcode_table[0x47] = Opcode(0x47, "LD B, A", 1, 4, self.LD())

        self.opcode_table[0x48] = Opcode(0x48, "LD C, B", 1, 4, self.LD())
        self.opcode_table[0x49] = Opcode(0x49, "LD C, C", 1, 4, self.LD())
        self.opcode_table[0x4A] = Opcode(0x4A, "LD C, D", 1, 4, self.LD())
        self.opcode_table[0x4B] = Opcode(0x4B, "LD C, E", 1, 4, self.LD())
        self.opcode_table[0x4C] = Opcode(0x4C, "LD C, H", 1, 4, self.LD())
        self.opcode_table[0x4D] = Opcode(0x4D, "LD C, L", 1, 4, self.LD())
        self.opcode_table[0x4E] = Opcode(0x4E, "LD C, (HL)", 1, 8, self.LD_R_HL())
        self.opcode_table[0x4F] = Opcode(0x4F, "LD C, A", 1, 4, self.LD())

        self.opcode_table[0x50] = Opcode(0x50, "LD D, B", 1, 4, self.LD())
        self.opcode_table[0x51] = Opcode(0x51, "LD D, C", 1, 4, self.LD())
        self.opcode_table[0x52] = Opcode(0x52, "LD D, D", 1, 4, self.LD())
        self.opcode_table[0x53] = Opcode(0x53, "LD D, E", 1, 4, self.LD())
        self.opcode_table[0x54] = Opcode(0x54, "LD D, H", 1, 4, self.LD())
        self.opcode_table[0x55] = Opcode(0x55, "LD D, L", 1, 4, self.LD())
        self.opcode_table[0x56] = Opcode(0x56, "LD D, (HL)", 1, 8, self.LD_R_HL())
        self.opcode_table[0x57] = Opcode(0x57, "LD D, A", 1, 4, self.LD())

        self.opcode_table[0x58] = Opcode(0x58, "LD E, B", 1, 4, self.LD())
        self.opcode_table[0x59] = Opcode(0x59, "LD E, C", 1, 4, self.LD())
        self.opcode_table[0x5A] = Opcode(0x5A, "LD E, D", 1, 4, self.LD())
        self.opcode_table[0x5B] = Opcode(0x5B, "LD E, E", 1, 4, self.LD())
        self.opcode_table[0x5C] = Opcode(0x5C, "LD E, H", 1, 4, self.LD())
        self.opcode_table[0x5D] = Opcode(0x5D, "LD E, L", 1, 4, self.LD())
        self.opcode_table[0x5E] = Opcode(0x5E, "LD E, (HL)", 1, 8, self.LD_R_HL())
        self.opcode_table[0x5F] = Opcode(0x5F, "LD E, A", 1, 4, self.LD())

        self.opcode_table[0x60] = Opcode(0x60, "LD H, B", 1, 4, self.LD())
        self.opcode_table[0x61] = Opcode(0x61, "LD H, C", 1, 4, self.LD())
        self.opcode_table[0x62] = Opcode(0x62, "LD H, D", 1, 4, self.LD())
        self.opcode_table[0x63] = Opcode(0x63, "LD H, E", 1, 4, self.LD())
        self.opcode_table[0x64] = Opcode(0x64, "LD H, H", 1, 4, self.LD())
        self.opcode_table[0x65] = Opcode(0x65, "LD H, L", 1, 4, self.LD())
        self.opcode_table[0x66] = Opcode(0x66, "LD H, (HL)", 1, 8, self.LD_R_HL())
        self.opcode_table[0x67] = Opcode(0x67, "LD H, A", 1, 4, self.LD())

        self.opcode_table[0x68] = Opcode(0x68, "LD L, B", 1, 4, self.LD())
        self.opcode_table[0x69] = Opcode(0x69, "LD L, C", 1, 4, self.LD())
        self.opcode_table[0x6A] = Opcode(0x6A, "LD L, D", 1, 4, self.LD())
        self.opcode_table[0x6B] = Opcode(0x6B, "LD L, E", 1, 4, self.LD())
        self.opcode_table[0x6C] = Opcode(0x6C, "LD L, H", 1, 4, self.LD())
        self.opcode_table[0x6D] = Opcode(0x6D, "LD L, L", 1, 4, self.LD())
        self.opcode_table[0x6E] = Opcode(0x6E, "LD L, (HL)", 1, 8, self.LD_R_HL())
        self.opcode_table[0x6F] = Opcode(0x6F, "LD L, A", 1, 4, self.LD())

        self.opcode_table[0x70] = Opcode(0x70, "LD (HL), B", 1, 8, self.LD_HL_R())
        self.opcode_table[0x71] = Opcode(0x71, "LD (HL), C", 1, 8, self.LD_HL_R())
        self.opcode_table[0x72] = Opcode(0x72, "LD (HL), D", 1, 8, self.LD_HL_R())
        self.opcode_table[0x73] = Opcode(0x73, "LD (HL), E", 1, 8, self.LD_HL_R())
        self.opcode_table[0x74] = Opcode(0x74, "LD (HL), H", 1, 8, self.LD_HL_R())
        self.opcode_table[0x75] = Opcode(0x75, "LD (HL), L", 1, 8, self.LD_HL_R())
        self.opcode_table[0x77] = Opcode(0x77, "LD (HL), A", 1, 8, self.LD_HL_R())

        self.opcode_table[0x78] = Opcode(0x78, "LD A, B", 1, 4, self.LD())
        self.opcode_table[0x79] = Opcode(0x79, "LD A, C", 1, 4, self.LD())
        self.opcode_table[0x7A] = Opcode(0x7A, "LD A, D", 1, 4, self.LD())
        self.opcode_table[0x7B] = Opcode(0x7B, "LD A, E", 1, 4, self.LD())
        self.opcode_table[0x7C] = Opcode(0x7C, "LD A, H", 1, 4, self.LD())
        self.opcode_table[0x7D] = Opcode(0x7D, "LD A, L", 1, 4, self.LD())
        self.opcode_table[0x7E] = Opcode(0x7E, "LD A, (HL)", 1, 8, self.LD_R_HL())
        self.opcode_table[0x7F] = Opcode(0x7F, "LD A, A", 1, 4, self.LD())

        self.opcode_table[0x06] = Opcode(0x06, "LD B, n8", 2, 8, self.LD_R_N())
        self.opcode_table[0x0E] = Opcode(0x0E, "LD C, n8", 2, 8, self.LD_R_N())
        self.opcode_table[0x16] = Opcode(0x16, "LD D, n8", 2, 8, self.LD_R_N())
        self.opcode_table[0x1E] = Opcode(0x1E, "LD E, n8", 2, 8, self.LD_R_N())
        self.opcode_table[0x26] = Opcode(0x26, "LD H, n8", 2, 8, self.LD_R_N())
        self.opcode_table[0x2E] = Opcode(0x2E, "LD L, n8", 2, 8, self.LD_R_N())
        self.opcode_table[0x36] = Opcode(0x36, "LD (HL), n8", 2, 12, self.LD_HL_N())
        self.opcode_table[0x3E] = Opcode(0x3E, "LD A, n8", 2, 8, self.LD_R_N())

        self.opcode_table[0x02] = Opcode(0x02, "LD (BC), A", 1, 8, self.LD_BC_A())
        self.opcode_table[0x12] = Opcode(0x12, "LD (DE), A", 1, 8, self.LD_DE_A())
        self.opcode_table[0x22] = Opcode(0x22, "LD (HL+), A", 1, 8, self.LD_HL_PLUS_A()) 
        self.opcode_table[0x32] = Opcode(0x32, "LD (HL-), A", 1, 8, self.LD_HL_MINUS_A())  
        self.opcode_table[0x0A] = Opcode(0x0A, "LD A, (BC)", 1, 8, self.LD_A_BC())
        self.opcode_table[0x1A] = Opcode(0x1A, "LD A, (DE)", 1, 8, self.LD_A_DE())
        self.opcode_table[0x2A] = Opcode(0x2A, "LD A, (HL+)", 1, 8, self.LD_A_HL_PLUS()) 
        self.opcode_table[0x3A] = Opcode(0x3A, "LD A, (HL-)", 1, 8, self.LD_A_HL_MINUS()) 

        self.opcode_table[0x08] = Opcode(0x08, "LD (n16), SP", 3, 20, self.LD_A16_SP())
        self.opcode_table[0xF9] = Opcode(0xF9, "LD SP, HL", 1, 8, self.LD_SP_HL())
        self.opcode_table[0xF8] = Opcode(0xF8, "LD HL, SP+e8", 2, 12, self.LD_HL_SP_E())
                                         

        self.opcode_table[0xE0] = Opcode(0xE0, "LDH (n8), A", 2, 12, self.LDH_N_A())
        self.opcode_table[0xF0] = Opcode(0xF0, "LDH A, (n8)", 3, 12, self.LDH_A_N())
        self.opcode_table[0xE2] = Opcode(0xE2, "LDH (C), A", 1, 8, self.LDH_C_A())
        self.opcode_table[0xF2] = Opcode(0xF2, "LDH A, (C)", 1, 8, self.LDH_A_C())

        self.opcode_table[0xEA] = Opcode(0xEA, "LD (n16), A", 3, 16, self.LD_N16_A())
        self.opcode_table[0xFA] = Opcode(0xFA, "LD A, (n16)", 3, 16, self.LD_A_N16())

        self.opcode_table[0x01] = Opcode(0x01, "LD BC, n16", 3, 12, self.LD_BC_DE_HL_SP_N16())
        self.opcode_table[0x11] = Opcode(0x11, "LD DE, n16", 3, 12, self.LD_BC_DE_HL_SP_N16())
        self.opcode_table[0x21] = Opcode(0x21, "LD HL, n16", 3, 12, self.LD_BC_DE_HL_SP_N16())
        self.opcode_table[0x31] = Opcode(0x31, "LD SP, n16", 3, 12, self.LD_BC_DE_HL_SP_N16())

        self.opcode_table[0x04] = Opcode(0x04, "INC B", 1, 4, self.INC_8())
        self.opcode_table[0x0C] = Opcode(0x0C, "INC C", 1, 4, self.INC_8())
        self.opcode_table[0x14] = Opcode(0x14, "INC D", 1, 4, self.INC_8())
        self.opcode_table[0x1C] = Opcode(0x1C, "INC E", 1, 4, self.INC_8())
        self.opcode_table[0x24] = Opcode(0x24, "INC H", 1, 4, self.INC_8())
        self.opcode_table[0x2C] = Opcode(0x2C, "INC L", 1, 4, self.INC_8())
        self.opcode_table[0x34] = Opcode(0x34, "INC (HL)", 3, 12, self.INC_HL())
        self.opcode_table[0x3C] = Opcode(0x3C, "INC A", 1, 4, self.INC_8())

        self.opcode_table[0x03] = Opcode(0x03, "INC BC", 2, 8, self.INC_16())
        self.opcode_table[0x13] = Opcode(0x13, "INC DE", 2, 8, self.INC_16())
        self.opcode_table[0x23] = Opcode(0x23, "INC HL", 2, 8, self.INC_16())
        self.opcode_table[0x33] = Opcode(0x33, "INC SP", 2, 8, self.INC_16())

        self.opcode_table[0x05] = Opcode(0x05, "DEC B", 1, 4, self.DEC_8())
        self.opcode_table[0x0D] = Opcode(0x0D, "DEC C", 1, 4, self.DEC_8())
        self.opcode_table[0x15] = Opcode(0x15, "DEC D", 1, 4, self.DEC_8())
        self.opcode_table[0x1D] = Opcode(0x1D, "DEC E", 1, 4, self.DEC_8())
        self.opcode_table[0x25] = Opcode(0x25, "DEC H", 1, 4, self.DEC_8())
        self.opcode_table[0x2D] = Opcode(0x2D, "DEC L", 1, 4, self.DEC_8())
        self.opcode_table[0x35] = Opcode(0x35, "DEC (HL)", 3, 12, self.DEC_HL())
        self.opcode_table[0x3D] = Opcode(0x3D, "DEC A", 1, 4, self.DEC_8())

        self.opcode_table[0x0B] = Opcode(0x0B, "DEC BC", 2, 8, self.DEC_16())
        self.opcode_table[0x1B] = Opcode(0x1B, "DEC DE", 2, 8, self.DEC_16())
        self.opcode_table[0x2B] = Opcode(0x2B, "DEC HL", 2, 8, self.DEC_16())
        self.opcode_table[0x3B] = Opcode(0x3B, "DEC SP", 2, 8, self.DEC_16())

        # 8-bit ADD (ADD A, r8 / (HL))
        self.opcode_table[0x80] = Opcode(0x80, "ADD A, B", 1, 4, self.ADD_8())
        self.opcode_table[0x81] = Opcode(0x81, "ADD A, C", 1, 4, self.ADD_8())
        self.opcode_table[0x82] = Opcode(0x82, "ADD A, D", 1, 4, self.ADD_8())
        self.opcode_table[0x83] = Opcode(0x83, "ADD A, E", 1, 4, self.ADD_8())
        self.opcode_table[0x84] = Opcode(0x84, "ADD A, H", 1, 4, self.ADD_8())
        self.opcode_table[0x85] = Opcode(0x85, "ADD A, L", 1, 4, self.ADD_8())
        self.opcode_table[0x86] = Opcode(0x86, "ADD A, (HL)", 2, 8, self.ADD_8())
        self.opcode_table[0x87] = Opcode(0x87, "ADD A, A", 1, 4, self.ADD_8())

        # 8-bit Immediate ADD
        self.opcode_table[0xC6] = Opcode(0xC6, "ADD A, n8", 2, 8, self.ADD_A_N())

        # 16-bit ADD (ADD HL, r16)
        self.opcode_table[0x09] = Opcode(0x09, "ADD HL, BC", 1, 8, self.ADD_16())
        self.opcode_table[0x19] = Opcode(0x19, "ADD HL, DE", 1, 8, self.ADD_16())
        self.opcode_table[0x29] = Opcode(0x29, "ADD HL, HL", 1, 8, self.ADD_16())
        self.opcode_table[0x39] = Opcode(0x39, "ADD HL, SP", 1, 8, self.ADD_16())

        # 16-bit SP ADD (ADD SP, e8)
        self.opcode_table[0xE8] = Opcode(0xE8, "ADD SP, e8", 2, 16, self.ADD_SP_E())

        # 8-bit SUB (SUB A, r8 / (HL))
        self.opcode_table[0x90] = Opcode(0x90, "SUB A, B", 1, 4, self.SUB_8())
        self.opcode_table[0x91] = Opcode(0x91, "SUB A, C", 1, 4, self.SUB_8())
        self.opcode_table[0x92] = Opcode(0x92, "SUB A, D", 1, 4, self.SUB_8())
        self.opcode_table[0x93] = Opcode(0x93, "SUB A, E", 1, 4, self.SUB_8())
        self.opcode_table[0x94] = Opcode(0x94, "SUB A, H", 1, 4, self.SUB_8())
        self.opcode_table[0x95] = Opcode(0x95, "SUB A, L", 1, 4, self.SUB_8())
        self.opcode_table[0x96] = Opcode(0x96, "SUB A, (HL)", 2, 8, self.SUB_8())
        self.opcode_table[0x97] = Opcode(0x97, "SUB A, A", 1, 4, self.SUB_8())

        # 8-bit Immediate SUB
        self.opcode_table[0xD6] = Opcode(0xD6, "SUB A, n8", 2, 8, self.SUB_A_N())


        self.opcode_table[0x88] = Opcode(0x88, "ADC A, B", 1, 4, self.ADC_8())
        self.opcode_table[0x89] = Opcode(0x89, "ADC A, C", 1, 4, self.ADC_8())
        self.opcode_table[0x8A] = Opcode(0x8A, "ADC A, D", 1, 4, self.ADC_8())
        self.opcode_table[0x8B] = Opcode(0x8B, "ADC A, E", 1, 4, self.ADC_8())
        self.opcode_table[0x8C] = Opcode(0x8C, "ADC A, H", 1, 4, self.ADC_8())
        self.opcode_table[0x8D] = Opcode(0x8D, "ADC A, L", 1, 4, self.ADC_8())
        self.opcode_table[0x8E] = Opcode(0x8E, "ADC A, (HL)", 1, 8, self.ADC_8())
        self.opcode_table[0x8F] = Opcode(0x8F, "ADC A, A", 1, 4, self.ADC_8())

        self.opcode_table[0xCE] = Opcode(0xCE, "ADC A, n8", 2, 8, self.ADC_N())


        self.opcode_table[0xB0] = Opcode(0xB0, "OR A, B", 1, 4, self.OR_8())
        self.opcode_table[0xB1] = Opcode(0xB1, "OR A, C", 1, 4, self.OR_8())
        self.opcode_table[0xB2] = Opcode(0xB2, "OR A, D", 1, 4, self.OR_8())
        self.opcode_table[0xB3] = Opcode(0xB3, "OR A, E", 1, 4, self.OR_8())
        self.opcode_table[0xB4] = Opcode(0xB4, "OR A, H", 1, 4, self.OR_8())
        self.opcode_table[0xB5] = Opcode(0xB5, "OR A, L", 1, 4, self.OR_8())
        self.opcode_table[0xB6] = Opcode(0xB6, "OR A, (HL)", 1, 8, self.OR_8())
        self.opcode_table[0xB7] = Opcode(0xB7, "OR A, A", 1, 4, self.OR_8())

        self.opcode_table[0xF6] = Opcode(0xF6, "OR A, n8", 2, 8, self.OR_A_N())

        self.opcode_table[0xA0] = Opcode(0xA0, "AND A, B", 1, 4, self.AND_8())
        self.opcode_table[0xA1] = Opcode(0xA1, "AND A, C", 1, 4, self.AND_8())
        self.opcode_table[0xA2] = Opcode(0xA2, "AND A, D", 1, 4, self.AND_8())
        self.opcode_table[0xA3] = Opcode(0xA3, "AND A, E", 1, 4, self.AND_8())
        self.opcode_table[0xA4] = Opcode(0xA4, "AND A, H", 1, 4, self.AND_8())
        self.opcode_table[0xA5] = Opcode(0xA5, "AND A, L", 1, 4, self.AND_8())
        self.opcode_table[0xA6] = Opcode(0xA6, "AND A, (HL)", 1, 8, self.AND_8())
        self.opcode_table[0xA7] = Opcode(0xA7, "AND A, A", 1, 4, self.AND_8())

        self.opcode_table[0xE6] = Opcode(0xE6, "AND A, n8", 2, 8, self.AND_A_N())

        self.opcode_table[0xB8] = Opcode(0xB8, "CP A, B", 1, 4, self.COMP())
        self.opcode_table[0xB9] = Opcode(0xB9, "CP A, C", 1, 4, self.COMP())
        self.opcode_table[0xBA] = Opcode(0xBA, "CP A, D", 1, 4, self.COMP())
        self.opcode_table[0xBB] = Opcode(0xBB, "CP A, E", 1, 4, self.COMP())
        self.opcode_table[0xBC] = Opcode(0xBC, "CP A, H", 1, 4, self.COMP())
        self.opcode_table[0xBD] = Opcode(0xBD, "CP A, L", 1, 4, self.COMP())
        self.opcode_table[0xBE] = Opcode(0xBE, "CP A, (HL)", 1, 8, self.COMP())
        self.opcode_table[0xBF] = Opcode(0xBF, "CP A, A", 1, 4, self.COMP())

        self.opcode_table[0xFE] = Opcode(0xFE, "CP A, n8", 2, 8, self.COMP_N())

        self.opcode_table[0xA8] = Opcode(0xA8, "XOR A, B", 1, 4, self.XOR_8())
        self.opcode_table[0xA9] = Opcode(0xA9, "XOR A, C", 1, 4, self.XOR_8())
        self.opcode_table[0xAA] = Opcode(0xAA, "XOR A, D", 1, 4, self.XOR_8())
        self.opcode_table[0xAB] = Opcode(0xAB, "XOR A, E", 1, 4, self.XOR_8())
        self.opcode_table[0xAC] = Opcode(0xAC, "XOR A, H", 1, 4, self.XOR_8())
        self.opcode_table[0xAD] = Opcode(0xAD, "XOR A, L", 1, 4, self.XOR_8())
        self.opcode_table[0xAE] = Opcode(0xAE, "XOR A, (HL)", 1, 8, self.XOR_8())
        self.opcode_table[0xAF] = Opcode(0xAF, "XOR A, A", 1, 4, self.XOR_8())

        self.opcode_table[0xEE] = Opcode(0xEE, "XOR A, n8", 2, 8, self.XOR_A_N())

        self.opcode_table[0x98] = Opcode(0x98, "SBC A, B", 1, 4, self.SBC())
        self.opcode_table[0x99] = Opcode(0x99, "SBC A, C", 1, 4, self.SBC())
        self.opcode_table[0x9A] = Opcode(0x9A, "SBC A, D", 1, 4, self.SBC())
        self.opcode_table[0x9B] = Opcode(0x9B, "SBC A, E", 1, 4, self.SBC())
        self.opcode_table[0x9C] = Opcode(0x9C, "SBC A, H", 1, 4, self.SBC())
        self.opcode_table[0x9D] = Opcode(0x9D, "SBC A, L", 1, 4, self.SBC())
        self.opcode_table[0x9E] = Opcode(0x9E, "SBC A, (HL)", 1, 8, self.SBC())
        self.opcode_table[0x9F] = Opcode(0x9F, "SBC A, A", 1, 4, self.SBC())

        self.opcode_table[0xDE] = Opcode(0xDE, "SBC A, n8", 2, 8, self.SBC_A_N())


        # RLC opcodes
        self.cb_opcode_table[0x00] = Opcode(0x00, "RLC B", 2, 8, self.RLC())
        self.cb_opcode_table[0x01] = Opcode(0x01, "RLC C", 2, 8, self.RLC())
        self.cb_opcode_table[0x02] = Opcode(0x02, "RLC D", 2, 8, self.RLC())
        self.cb_opcode_table[0x03] = Opcode(0x03, "RLC E", 2, 8, self.RLC())
        self.cb_opcode_table[0x04] = Opcode(0x04, "RLC H", 2, 8, self.RLC())
        self.cb_opcode_table[0x05] = Opcode(0x05, "RLC L", 2, 8, self.RLC())
        self.cb_opcode_table[0x06] = Opcode(0x06, "RLC (HL)", 2, 16, self.RLC())
        self.cb_opcode_table[0x07] = Opcode(0x07, "RLC A", 2, 8, self.RLC())

        # RRC opcodes
        self.cb_opcode_table[0x08] = Opcode(0x08, "RRC B", 2, 8, self.RRC())
        self.cb_opcode_table[0x09] = Opcode(0x09, "RRC C", 2, 8, self.RRC())
        self.cb_opcode_table[0x0A] = Opcode(0x0A, "RRC D", 2, 8, self.RRC())
        self.cb_opcode_table[0x0B] = Opcode(0x0B, "RRC E", 2, 8, self.RRC())
        self.cb_opcode_table[0x0C] = Opcode(0x0C, "RRC H", 2, 8, self.RRC())
        self.cb_opcode_table[0x0D] = Opcode(0x0D, "RRC L", 2, 8, self.RRC())
        self.cb_opcode_table[0x0E] = Opcode(0x0E, "RRC (HL)", 2, 16, self.RRC())
        self.cb_opcode_table[0x0F] = Opcode(0x0F, "RRC A", 2, 8, self.RRC())

        # RL opcodes
        self.cb_opcode_table[0x10] = Opcode(0x10, "RL B", 2, 8, self.RL())
        self.cb_opcode_table[0x11] = Opcode(0x11, "RL C", 2, 8, self.RL())
        self.cb_opcode_table[0x12] = Opcode(0x12, "RL D", 2, 8, self.RL())
        self.cb_opcode_table[0x13] = Opcode(0x13, "RL E", 2, 8, self.RL())
        self.cb_opcode_table[0x14] = Opcode(0x14, "RL H", 2, 8, self.RL())
        self.cb_opcode_table[0x15] = Opcode(0x15, "RL L", 2, 8, self.RL())
        self.cb_opcode_table[0x16] = Opcode(0x16, "RL (HL)", 2, 16, self.RL())
        self.cb_opcode_table[0x17] = Opcode(0x17, "RL A", 2, 8, self.RL())
        # RR opcodes
        self.cb_opcode_table[0x18] = Opcode(0x18, "RR B", 2, 8, self.RR())
        self.cb_opcode_table[0x19] = Opcode(0x19, "RR C", 2, 8, self.RR())
        self.cb_opcode_table[0x1A] = Opcode(0x1A, "RR D", 2, 8, self.RR())
        self.cb_opcode_table[0x1B] = Opcode(0x1B, "RR E", 2, 8, self.RR())
        self.cb_opcode_table[0x1C] = Opcode(0x1C, "RR H", 2, 8, self.RR())
        self.cb_opcode_table[0x1D] = Opcode(0x1D, "RR L", 2, 8, self.RR())
        self.cb_opcode_table[0x1E] = Opcode(0x1E, "RR (HL)", 2, 16, self.RR())
        self.cb_opcode_table[0x1F] = Opcode(0x1F, "RR A", 2, 8, self.RR())

        # SLA opcodes
        self.cb_opcode_table[0x20] = Opcode(0x20, "SLA B", 2, 8, self.SLA())
        self.cb_opcode_table[0x21] = Opcode(0x21, "SLA C", 2, 8, self.SLA())
        self.cb_opcode_table[0x22] = Opcode(0x22, "SLA D", 2, 8, self.SLA())
        self.cb_opcode_table[0x23] = Opcode(0x23, "SLA E", 2, 8, self.SLA())
        self.cb_opcode_table[0x24] = Opcode(0x24, "SLA H", 2, 8, self.SLA())
        self.cb_opcode_table[0x25] = Opcode(0x25, "SLA L", 2, 8, self.SLA())
        self.cb_opcode_table[0x26] = Opcode(0x26, "SLA (HL)", 2, 16, self.SLA())
        self.cb_opcode_table[0x27] = Opcode(0x27, "SLA A", 2, 8, self.SLA())

        # SRA opcodes
        self.cb_opcode_table[0x28] = Opcode(0x28, "SRA B", 2, 8, self.SRA())
        self.cb_opcode_table[0x29] = Opcode(0x29, "SRA C", 2, 8, self.SRA())
        self.cb_opcode_table[0x2A] = Opcode(0x2A, "SRA D", 2, 8, self.SRA())
        self.cb_opcode_table[0x2B] = Opcode(0x2B, "SRA E", 2, 8, self.SRA())
        self.cb_opcode_table[0x2C] = Opcode(0x2C, "SRA H", 2, 8, self.SRA())
        self.cb_opcode_table[0x2D] = Opcode(0x2D, "SRA L", 2, 8, self.SRA())
        self.cb_opcode_table[0x2E] = Opcode(0x2E, "SRA (HL)", 2, 16, self.SRA())
        self.cb_opcode_table[0x2F] = Opcode(0x2F, "SRA A", 2, 8, self.SRA())

        # SWAP opcodes
        self.cb_opcode_table[0x30] = Opcode(0x30, "SWAP B", 2, 8, self.SWAP())
        self.cb_opcode_table[0x31] = Opcode(0x31, "SWAP C", 2, 8, self.SWAP())
        self.cb_opcode_table[0x32] = Opcode(0x32, "SWAP D", 2, 8, self.SWAP())
        self.cb_opcode_table[0x33] = Opcode(0x33, "SWAP E", 2, 8, self.SWAP())
        self.cb_opcode_table[0x34] = Opcode(0x34, "SWAP H", 2, 8, self.SWAP())
        self.cb_opcode_table[0x35] = Opcode(0x35, "SWAP L", 2, 8, self.SWAP())
        self.cb_opcode_table[0x36] = Opcode(0x36, "SWAP (HL)", 2, 16, self.SWAP())
        self.cb_opcode_table[0x37] = Opcode(0x37, "SWAP A", 2, 8, self.SWAP())

        # SRL opcodes
        self.cb_opcode_table[0x38] = Opcode(0x38, "SRL B", 2, 8, self.SRL())
        self.cb_opcode_table[0x39] = Opcode(0x39, "SRL C", 2, 8, self.SRL())
        self.cb_opcode_table[0x3A] = Opcode(0x3A, "SRL D", 2, 8, self.SRL())
        self.cb_opcode_table[0x3B] = Opcode(0x3B, "SRL E", 2, 8, self.SRL())
        self.cb_opcode_table[0x3C] = Opcode(0x3C, "SRL H", 2, 8, self.SRL())
        self.cb_opcode_table[0x3D] = Opcode(0x3D, "SRL L", 2, 8, self.SRL())
        self.cb_opcode_table[0x3E] = Opcode(0x3E, "SRL (HL)", 2, 16, self.SRL())
        self.cb_opcode_table[0x3F] = Opcode(0x3F, "SRL A", 2, 8, self.SRL())


        # BIT 0
        self.cb_opcode_table[0x40] = Opcode(0x40, "BIT 0, B", 2, 8, self.BIT(0, b_REG))
        self.cb_opcode_table[0x41] = Opcode(0x41, "BIT 0, C", 2, 8, self.BIT(0, c_REG))
        self.cb_opcode_table[0x42] = Opcode(0x42, "BIT 0, D", 2, 8, self.BIT(0, d_REG))
        self.cb_opcode_table[0x43] = Opcode(0x43, "BIT 0, E", 2, 8, self.BIT(0, e_REG))
        self.cb_opcode_table[0x44] = Opcode(0x44, "BIT 0, H", 2, 8, self.BIT(0, h_REG))
        self.cb_opcode_table[0x45] = Opcode(0x45, "BIT 0, L", 2, 8, self.BIT(0, l_REG))
        self.cb_opcode_table[0x46] = Opcode(0x46, "BIT 0, (HL)", 2, 12, self.BIT_HL(0))
        self.cb_opcode_table[0x47] = Opcode(0x47, "BIT 0, A", 2, 8, self.BIT(0, a_REG))

        # Repeat for BIT 1–7
        for bit in range(1, 8):
            offset = bit * 8
            self.cb_opcode_table[0x40 + offset] = Opcode(0x40 + offset, f"BIT {bit}, B", 2, 8, self.BIT(bit, b_REG))
            self.cb_opcode_table[0x41 + offset] = Opcode(0x41 + offset, f"BIT {bit}, C", 2, 8, self.BIT(bit, c_REG))
            self.cb_opcode_table[0x42 + offset] = Opcode(0x42 + offset, f"BIT {bit}, D", 2, 8, self.BIT(bit, d_REG))
            self.cb_opcode_table[0x43 + offset] = Opcode(0x43 + offset, f"BIT {bit}, E", 2, 8, self.BIT(bit, e_REG))
            self.cb_opcode_table[0x44 + offset] = Opcode(0x44 + offset, f"BIT {bit}, H", 2, 8, self.BIT(bit, h_REG))
            self.cb_opcode_table[0x45 + offset] = Opcode(0x45 + offset, f"BIT {bit}, L", 2, 8, self.BIT(bit, l_REG))
            self.cb_opcode_table[0x46 + offset] = Opcode(0x46 + offset, f"BIT {bit}, (HL)", 2, 12, self.BIT_HL(bit))
            self.cb_opcode_table[0x47 + offset] = Opcode(0x47 + offset, f"BIT {bit}, A", 2, 8, self.BIT(bit, a_REG))
                
        # RES 0
        self.cb_opcode_table[0x80] = Opcode(0x80, "RES 0, B", 2, 8, self.RES(0, b_REG))
        self.cb_opcode_table[0x81] = Opcode(0x81, "RES 0, C", 2, 8, self.RES(0, c_REG))
        self.cb_opcode_table[0x82] = Opcode(0x82, "RES 0, D", 2, 8, self.RES(0, d_REG))
        self.cb_opcode_table[0x83] = Opcode(0x83, "RES 0, E", 2, 8, self.RES(0, e_REG))
        self.cb_opcode_table[0x84] = Opcode(0x84, "RES 0, H", 2, 8, self.RES(0, h_REG))
        self.cb_opcode_table[0x85] = Opcode(0x85, "RES 0, L", 2, 8, self.RES(0, l_REG))
        self.cb_opcode_table[0x86] = Opcode(0x86, "RES 0, (HL)", 2, 16, self.RES_HL(0))
        self.cb_opcode_table[0x87] = Opcode(0x87, "RES 0, A", 2, 8, self.RES(0, a_REG))

        # Repeat for RES 1–7
        for bit in range(1, 8):
            offset = bit * 8
            self.cb_opcode_table[0x80 + offset] = Opcode(0x80 + offset, f"RES {bit}, B", 2, 8, self.RES(bit, b_REG))
            self.cb_opcode_table[0x81 + offset] = Opcode(0x81 + offset, f"RES {bit}, C", 2, 8, self.RES(bit, c_REG))
            self.cb_opcode_table[0x82 + offset] = Opcode(0x82 + offset, f"RES {bit}, D", 2, 8, self.RES(bit, d_REG))
            self.cb_opcode_table[0x83 + offset] = Opcode(0x83 + offset, f"RES {bit}, E", 2, 8, self.RES(bit, e_REG))
            self.cb_opcode_table[0x84 + offset] = Opcode(0x84 + offset, f"RES {bit}, H", 2, 8, self.RES(bit, h_REG))
            self.cb_opcode_table[0x85 + offset] = Opcode(0x85 + offset, f"RES {bit}, L", 2, 8, self.RES(bit, l_REG))
            self.cb_opcode_table[0x86 + offset] = Opcode(0x86 + offset, f"RES {bit}, (HL)", 2, 16, self.RES_HL(bit))
            self.cb_opcode_table[0x87 + offset] = Opcode(0x87 + offset, f"RES {bit}, A", 2, 8, self.RES(bit, a_REG))

            # SET 0
        self.cb_opcode_table[0xC0] = Opcode(0xC0, "SET 0, B", 2, 8, self.SET(0, b_REG))
        self.cb_opcode_table[0xC1] = Opcode(0xC1, "SET 0, C", 2, 8, self.SET(0, c_REG))
        self.cb_opcode_table[0xC2] = Opcode(0xC2, "SET 0, D", 2, 8, self.SET(0, d_REG))
        self.cb_opcode_table[0xC3] = Opcode(0xC3, "SET 0, E", 2, 8, self.SET(0, e_REG))
        self.cb_opcode_table[0xC4] = Opcode(0xC4, "SET 0, H", 2, 8, self.SET(0, h_REG))
        self.cb_opcode_table[0xC5] = Opcode(0xC5, "SET 0, L", 2, 8, self.SET(0, l_REG))
        self.cb_opcode_table[0xC6] = Opcode(0xC6, "SET 0, (HL)", 2, 16, self.SET_HL(0))
        self.cb_opcode_table[0xC7] = Opcode(0xC7, "SET 0, A", 2, 8, self.SET(0, a_REG))

        # Repeat for SET 1–7
        for bit in range(1, 8):
            offset = bit * 8
            self.cb_opcode_table[0xC0 + offset] = Opcode(0xC0 + offset, f"SET {bit}, B", 2, 8, self.SET(bit, b_REG))
            self.cb_opcode_table[0xC1 + offset] = Opcode(0xC1 + offset, f"SET {bit}, C", 2, 8, self.SET(bit, c_REG))
            self.cb_opcode_table[0xC2 + offset] = Opcode(0xC2 + offset, f"SET {bit}, D", 2, 8, self.SET(bit, d_REG))
            self.cb_opcode_table[0xC3 + offset] = Opcode(0xC3 + offset, f"SET {bit}, E", 2, 8, self.SET(bit, e_REG))
            self.cb_opcode_table[0xC4 + offset] = Opcode(0xC4 + offset, f"SET {bit}, H", 2, 8, self.SET(bit, h_REG))
            self.cb_opcode_table[0xC5 + offset] = Opcode(0xC5 + offset, f"SET {bit}, L", 2, 8, self.SET(bit, l_REG))
            self.cb_opcode_table[0xC6 + offset] = Opcode(0xC6 + offset, f"SET {bit}, (HL)", 2, 16, self.SET_HL(bit))
            self.cb_opcode_table[0xC7 + offset] = Opcode(0xC7 + offset, f"SET {bit}, A",2, 8, self.SET(bit, a_REG))




        self.current_Opcode = self.opcode_table[0x00]

#endregion




# Create the CPU instance and load the ROM
gb = cpu()
gb.initialize_opcodes()
gb.init()
gb.load_rom("dm.gb")
gb.read_rom_header()



#LOAD COMPARISON LOG
gb.open_log("2.txt")

# Main game loop
frame_duration = 1 / 60  # 60 FPS target
while True:
    start_time = time.time()

    # Execute one frame
    gb.MAIN()

    # Maintain 60 FPS
    elapsed_time = time.time() - start_time
    sleep_time = frame_duration - elapsed_time
    if sleep_time > 0:
        time.sleep(sleep_time)


