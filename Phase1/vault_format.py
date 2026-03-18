import struct
import json

def write_vault(filepath: str, header_dict: dict, encrypted_body: bytes):
    """Writes the binary PMV1 vault format."""
    header_json = json.dumps(header_dict).encode('utf-8')
    header_len = len(header_json)
    
    with open(filepath, 'wb') as f:
        f.write(b'PMV1') # Magic Number
        f.write(struct.pack('<I', header_len)) # Unsigned 32-bit int, little-endian
        f.write(header_json)
        f.write(encrypted_body)

def read_vault(filepath: str):
    """Reads and parses the binary PMV1 vault format."""
    with open(filepath, 'rb') as f:
        magic = f.read(4)
        if magic != b'PMV1':
            raise ValueError("Invalid vault format")
            
        # Unpack the 4-byte little-endian integer to get header length
        header_len_bytes = f.read(4)
        header_len = struct.unpack('<I', header_len_bytes)[0]
        
        # Read the exact length of the JSON header
        header_bytes = f.read(header_len)
        header = json.loads(header_bytes.decode('utf-8'))
        
        # Everything else is the encrypted AEAD payload
        encrypted_body = f.read()
        
    return header, encrypted_body, header_bytes
