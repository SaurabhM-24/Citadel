import os
import getpass
import cbor2
import uuid
import json
import secrets
import time
import pyperclip
from datetime import datetime, timezone
from crypto import derive_master_key, encrypt_data, decrypt_data
from vault_format import write_vault, read_vault

def init_vault(vault_path: str):
    password = getpass.getpass("Enter new Master Password: ")
    confirm = getpass.getpass("Confirm Master Password: ")
    if password != confirm:
        print("Error: Passwords do not match.")
        return

    password_bytes = password.encode('utf-8')
    print("Deriving cryptographic keys... this may take a second.")
    salt = os.urandom(16)
    mk = derive_master_key(password_bytes, salt)

    vk = os.urandom(32)
    vk_wrapped = encrypt_data(mk, vk)

    vault_data = {
        "vk_wrapped": vk_wrapped,
        "items": [],
        "vault_metadata": {}
    }
    payload_bytes = cbor2.dumps(vault_data)

    header = {
        "format_version": 1,
        "kdf": "argon2id",
        "kdf_params": {"mem": 262144, "time": 3, "parallel": 4},
        "salt": salt.hex(),
        "vault_id": str(uuid.uuid4()),
        "created_at": datetime.now(timezone.utc).isoformat()
    }

    header_bytes = json.dumps(header).encode('utf-8')
    
    # CRITICAL SPEC FIX: Encrypting outer payload with MK
    encrypted_payload = encrypt_data(mk, payload_bytes, aad=header_bytes)

    write_vault(vault_path, header, encrypted_payload)

    # Clean up memory
    del password_bytes
    del mk
    del vk

    print(f"Success! Secure vault initialized at {vault_path}")

def add_entry(vault_path: str, title: str, username: str, generate: bool):
    if not os.path.exists(vault_path):
        print(f"Error: Vault not found at {vault_path}")
        return

    password = getpass.getpass("Enter Master Password to unlock: ")

    try:
        # 1. Read vault and derive MK
        header, encrypted_payload, header_bytes = read_vault(vault_path)
        salt = bytes.fromhex(header["salt"])

        print("Unlocking vault...")
        mk = derive_master_key(password.encode('utf-8'), salt)

        # 2. Decrypt outer shell with MK
        payload_bytes = decrypt_data(mk, encrypted_payload, aad=header_bytes)
        vault_data = cbor2.loads(payload_bytes)

        # 3. Unwrap VK
        vk = decrypt_data(mk, vault_data["vk_wrapped"])

        # 4. Handle Item Key (IK) generation
        item_id = str(uuid.uuid4())
        if generate:
            item_pwd = secrets.token_urlsafe(16)
            print(f"Generated secure password: {item_pwd}")
        else:
            item_pwd = getpass.getpass(f"Enter password for {title}: ")

        ik = os.urandom(32)

        # 5. Encrypt item payload, wrap IK with VK
        item_payload = json.dumps({"title": title, "username": username, "password": item_pwd}).encode('utf-8')
        encrypted_item_payload = encrypt_data(ik, item_payload)
        ik_wrapped = encrypt_data(vk, ik)

        now = datetime.now(timezone.utc).isoformat()
        new_item = {
            "item_id": item_id,
            "ik_wrapped": ik_wrapped,
            "payload": encrypted_item_payload,
            "version": 1,
            "created_at": now,
            "updated_at": now
        }
        vault_data["items"].append(new_item)

        # 6. Re-encrypt and save
        new_payload_bytes = cbor2.dumps(vault_data)
        
        # FIX: Force the AAD bytes to match exactly what write_vault will output
        new_header_bytes = json.dumps(header).encode('utf-8') 
        
        new_encrypted_payload = encrypt_data(mk, new_payload_bytes, aad=new_header_bytes)
        write_vault(vault_path, header, new_encrypted_payload)
        print(f"Successfully added '{title}' to the vault!")

    except Exception as e:
        print(f"Decryption failed. Incorrect password or corrupted vault. Details: {e}")
def list_entries(vault_path: str):
    if not os.path.exists(vault_path):
        print(f"Error: Vault not found at {vault_path}")
        return

    password = getpass.getpass("Enter Master Password to unlock: ")

    try:
        # 1. Read vault and derive MK
        header, encrypted_payload, header_bytes = read_vault(vault_path)
        salt = bytes.fromhex(header["salt"])
        
        print("Unlocking vault...")
        mk = derive_master_key(password.encode('utf-8'), salt)

        # 2. Decrypt outer shell to access the item list
        payload_bytes = decrypt_data(mk, encrypted_payload, aad=header_bytes)
        vault_data = cbor2.loads(payload_bytes)

        items = vault_data.get("items", [])
        
        if not items:
            print("Vault is empty.")
            return

        # 3. Print the formatted table
        print(f"\n{'[item_id]':<38} {'[Title]'}")
        print("-" * 38 + "   " + "-" * 7)
        
        for item in items:
            # We only need to decrypt the specific item's payload to get its title
            # Wait, the spec says the title is encrypted inside the payload
            # So we DO need to unwrap the IK to read the title! Let's do that:
            
            vk = decrypt_data(mk, vault_data["vk_wrapped"])
            ik = decrypt_data(vk, item["ik_wrapped"])
            item_payload_bytes = decrypt_data(ik, item["payload"])
            item_data = json.loads(item_payload_bytes.decode('utf-8'))
            
            print(f"{item['item_id']:<38} {item_data.get('title', 'Unknown')}")

    except Exception as e:
        print(f"Decryption failed. Incorrect password or corrupted vault. Details: {e}")

def show_entry(vault_path: str, item_id: str):
    """Retrieves and displays a single entry."""
    if not os.path.exists(vault_path):
        print(f"Error: Vault not found at {vault_path}")
        return

    password = getpass.getpass("Enter Master Password to unlock: ")

    try:
        header, encrypted_payload, header_bytes = read_vault(vault_path)
        salt = bytes.fromhex(header["salt"])
        mk = derive_master_key(password.encode('utf-8'), salt)

        payload_bytes = decrypt_data(mk, encrypted_payload, aad=header_bytes)
        vault_data = cbor2.loads(payload_bytes)

        # Find the specific item in O(I) time
        target_item = next((item for item in vault_data.get("items", []) if item["item_id"] == item_id), None)
        
        if not target_item:
            print(f"Error: Item '{item_id}' not found.")
            return

        # Unwrap keys to access the payload
        vk = decrypt_data(mk, vault_data["vk_wrapped"])
        ik = decrypt_data(vk, target_item["ik_wrapped"])
        item_payload_bytes = decrypt_data(ik, target_item["payload"])
        item_data = json.loads(item_payload_bytes.decode('utf-8'))

        print(f"\n--- Item Details ---")
        print(f"ID:       {target_item['item_id']}")
        for key, value in item_data.items():
            print(f"{key.capitalize()}: {value}")
        print("--------------------")

    except Exception as e:
        print(f"Decryption failed. Details: {e}")

def copy_entry(vault_path: str, item_id: str, field: str):
    """Copies a field to the clipboard and clears it after 20 seconds."""
    if not os.path.exists(vault_path):
        print(f"Error: Vault not found.")
        return

    password = getpass.getpass("Enter Master Password to unlock: ")

    try:
        header, encrypted_payload, header_bytes = read_vault(vault_path)
        salt = bytes.fromhex(header["salt"])
        mk = derive_master_key(password.encode('utf-8'), salt)

        payload_bytes = decrypt_data(mk, encrypted_payload, aad=header_bytes)
        vault_data = cbor2.loads(payload_bytes)

        target_item = next((item for item in vault_data.get("items", []) if item["item_id"] == item_id), None)
        
        if not target_item:
            print(f"Error: Item '{item_id}' not found.")
            return

        vk = decrypt_data(mk, vault_data["vk_wrapped"])
        ik = decrypt_data(vk, target_item["ik_wrapped"])
        item_payload_bytes = decrypt_data(ik, target_item["payload"])
        item_data = json.loads(item_payload_bytes.decode('utf-8'))

        if field not in item_data:
            print(f"Error: Field '{field}' does not exist on this item.")
            return

        # Copy to clipboard
        pyperclip.copy(item_data[field])
        print(f"\n[SUCCESS] '{field}' copied to clipboard!")
        print("Clipboard will clear automatically in 20 seconds for security... (Do not close terminal)")
        
        # Security Feature: Clear clipboard after 20 seconds
        time.sleep(20)
        pyperclip.copy("")
        print("Clipboard cleared.")

    except Exception as e:
        print(f"Decryption failed. Details: {e}")
