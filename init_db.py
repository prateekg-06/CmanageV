"""
init_db.py – Storage Initialization and Administrator Provisioning Script
Initializes JSON data stores and allows administrators to provision
Client, Vendor, or Partner accounts or generate single-use invite codes.
"""

import argparse
import json
import os
import sys

import auth_service as auth
import data_handler as dh


def init_storage() -> None:
    """Ensure all JSON data files exist with valid initial structures."""
    defaults = [
        (dh.DATA_FILE, []),
        (auth.USERS_FILE, []),
        (auth.SESSIONS_FILE, {}),
        (auth.INVITES_FILE, []),
    ]
    for path, initial in defaults:
        if not os.path.exists(path):
            with open(path, "w", encoding="utf-8") as f:
                json.dump(initial, f, indent=4, ensure_ascii=False)
            print(f"Initialized {os.path.basename(path)}")
        else:
            print(f"Exists:     {os.path.basename(path)}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="CmanageV Storage Initialization & User Provisioning"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init", help="Initialize JSON storage files if missing")

    cu = sub.add_parser("create-user", help="Provision a user with a specific role")
    cu.add_argument("--name", required=True)
    cu.add_argument("--email", required=True)
    cu.add_argument("--password", required=True)
    cu.add_argument("--role", required=True, choices=auth.VALID_ROLES)

    ci = sub.add_parser("create-invite", help="Generate a Vendor/Partner invitation code")
    ci.add_argument("--role", required=True, choices=auth.ELEVATED_ROLES)
    ci.add_argument("--email", default=None, help="Optional email to bind this invite to")
    ci.add_argument("--ttl-hours", type=int, default=72)

    sub.add_parser("list-users", help="List all provisioned user accounts")

    args = parser.parse_args()

    if args.command == "init":
        init_storage()
        return 0

    if args.command == "create-user":
        init_storage()
        user = auth.provision_user(args.name, args.email, args.password, args.role)
        print(json.dumps(user, indent=2))
        return 0

    if args.command == "create-invite":
        init_storage()
        invite = auth.create_invite(args.role, email=args.email, ttl_hours=args.ttl_hours)
        print(json.dumps(invite, indent=2))
        return 0

    if args.command == "list-users":
        users = [
            {k: v for k, v in u.items() if k != "password_hash"}
            for u in auth.load_users()
        ]
        print(json.dumps(users, indent=2))
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
