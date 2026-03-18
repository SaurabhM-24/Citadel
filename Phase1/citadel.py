import argparse
from core import init_vault, add_entry, list_entries, show_entry, copy_entry

def main():
    parser = argparse.ArgumentParser(description="Project Citadel CLI")
    subparsers = parser.add_subparsers(dest="command")
    
    # Init Command
    init_parser = subparsers.add_parser("init")
    init_parser.add_argument("--vault", required=True)
    
    # Add Command
    add_parser = subparsers.add_parser("add")
    add_parser.add_argument("--vault", required=True)
    add_parser.add_argument("--title", required=True)
    add_parser.add_argument("--username", required=True)
    add_parser.add_argument("--generate", action="store_true")
    
    # List Command
    list_parser = subparsers.add_parser("list")
    list_parser.add_argument("--vault", required=True)
    
    # Show Command
    show_parser = subparsers.add_parser("show")
    show_parser.add_argument("item_id", help="The UUID of the item to show")
    show_parser.add_argument("--vault", required=True)
    
    # Copy Command
    copy_parser = subparsers.add_parser("copy")
    copy_parser.add_argument("item_id", help="The UUID of the item to copy")
    copy_parser.add_argument("--field", required=True, help="The field to copy (e.g., password)")
    copy_parser.add_argument("--vault", required=True)
    
    args = parser.parse_args()
    
    # The Routing Block
    if args.command == "init":
        init_vault(args.vault)
    elif args.command == "add":
        add_entry(args.vault, args.title, args.username, args.generate)
    elif args.command == "list":
        list_entries(args.vault)
    elif args.command == "show":
        show_entry(args.vault, args.item_id)
    elif args.command == "copy":
        copy_entry(args.vault, args.item_id, args.field)
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
