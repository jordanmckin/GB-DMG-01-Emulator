import json

# Load the opcode data from the file
with open('gb todo list.txt', 'r') as file:
    data = json.load(file)

# Extract unprefixed opcodes
opcodes = data.get("unprefixed", {})

# Prepare the output
output = []
for opcode, details in opcodes.items():
    mnemonic = details.get("mnemonic", "UNKNOWN")
    bytes_count = details.get("bytes", "?")
    cycles = details.get("cycles", [])
    flags = details.get("flags", {})
    
    # Format flags
    flag_str = " ".join([f"{key}:{value}" for key, value in flags.items()])
    # Format cycles
    cycles_str = "/".join(map(str, cycles))
    
    # Combine into a single line
    line = f"{opcode} {mnemonic} BYTES:{bytes_count} CYCLES:{cycles_str} FLAGS:[{flag_str}]"
    output.append(line)

# Print or write the output
for line in output:
    print(line)

# Optionally save to a file
with open('formatted_opcodes.txt', 'w') as output_file:
    output_file.write("\n".join(output))