import subprocess
from app.core.config import *
import logging
from app.services.scrap_utils import *
import time
import random

instaCreds = InstaCreds()


def main():
    accounts = get_instagram_accounts()
    usernames = [account[0] for account in accounts]
    passwords = [account[1] for account in accounts]
    for username, password in zip(usernames, passwords):
        command = f"instaloader --login {username} --password {password}"

        try:
            # Execute the command
            result = subprocess.run(
                command, shell=True, check=True, capture_output=True, text=True
            )

            # If you want to capture the output, you can access it using result.stdout
            print("Command output:", result.stdout)
        except subprocess.CalledProcessError as e:
            # If the command fails, you can handle the error here
            print("Error executing command:", e)
        time.sleep(random.randint(5, 30))


if __name__ == "__main__":
    main()
