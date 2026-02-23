"""Email account pool manager for concurrent test execution"""

import threading
import socket
import imaplib
from typing import Tuple, Optional, List, Dict, Any
from dataclasses import replace

from .data_models import EmailServerConfig


class EmailAccountPoolError(Exception):
    """Email account pool error"""

    pass


class EmailAccountPool:
    """Thread-safe pool of email accounts for concurrent test execution

    This pool manages multiple email accounts to prevent inbox conflicts
    when running tests concurrently. Each test acquires an account from
    the pool, uses it exclusively, then releases it back.

    Attributes:
        host: Email server hostname
        password: Shared password for all accounts
        smtp_port: SMTP port
        imap_port: IMAP port
        account_count: Number of accounts in the pool
        base_username: Base username pattern (e.g., "test" becomes "test1", "test2", etc.)
        base_email_domain: Email domain for constructing full email addresses
    """

    def __init__(
        self,
        base_config: EmailServerConfig,
        account_count: int = 8,
    ):
        """Initialize email account pool

        Args:
            base_config: Base email server configuration
            account_count: Number of accounts in the pool (default: 4)

        Note:
            The base_config.test_user should contain the base username pattern.
            For example, if test_user="test@localhost.localdomain", the pool
            will create accounts: test1@localhost.localdomain, test2@localhost.localdomain, etc.
        """
        self.base_config = base_config
        self.account_count = account_count

        # Parse base username and domain from test_user
        if "@" in base_config.test_user:
            self.base_username, self.base_email_domain = base_config.test_user.split(
                "@", 1
            )
        else:
            self.base_username = base_config.test_user
            self.base_email_domain = base_config.host

        # Thread-safety
        self._lock = threading.Lock()
        self._available_condition = threading.Condition(self._lock)

        # Create pool of available accounts
        self._available_accounts: List[str] = []
        self._all_accounts: List[str] = []

        for i in range(1, account_count + 1):
            username = f"{self.base_username}{i}@{self.base_email_domain}"
            self._available_accounts.append(username)
            self._all_accounts.append(username)

        # Track which accounts are in use
        self._in_use_accounts: set[str] = set()

        # Note: Initial setup is NOT done here because the first cleanup after
        # the first test will trigger a reset anyway (count will be wrong after
        # deleting the test email). This avoids redundant setup and speeds up
        # initialization.

    def acquire_account(self, timeout: Optional[float] = None) -> EmailServerConfig:
        """Acquire an email account from the pool

        Blocks until an account is available if pool is exhausted.

        Args:
            timeout: Optional timeout in seconds. If None, waits indefinitely.

        Returns:
            EmailServerConfig configured for the acquired account

        Raises:
            EmailAccountPoolError: If timeout expires or pool is exhausted
        """
        with self._available_condition:
            # Wait for an available account
            while not self._available_accounts:
                if not self._available_condition.wait(timeout=timeout):
                    raise EmailAccountPoolError(
                        f"Timeout waiting for available email account. "
                        f"Pool size: {self.account_count}, In use: {len(self._in_use_accounts)}"
                    )

            # Acquire account
            username = self._available_accounts.pop(0)
            self._in_use_accounts.add(username)

            # Create config for this account
            account_config = replace(self.base_config, test_user=username)

            return account_config

    def release_account(self, username: str) -> None:
        """Release an email account back to the pool

        Args:
            username: Full username (email address) to release

        Raises:
            EmailAccountPoolError: If account is not tracked or not in use
        """
        with self._available_condition:
            if username not in self._all_accounts:
                raise EmailAccountPoolError(
                    f"Cannot release unknown account: {username}. "
                    f"Known accounts: {self._all_accounts}"
                )

            if username not in self._in_use_accounts:
                raise EmailAccountPoolError(
                    f"Cannot release account that is not in use: {username}"
                )

            # Release account
            self._in_use_accounts.remove(username)
            self._available_accounts.append(username)

            # Notify waiting threads
            self._available_condition.notify()

    def get_pool_status(self) -> dict:
        """Get current pool status

        Returns:
            Dictionary with pool statistics
        """
        with self._lock:
            return {
                "total_accounts": self.account_count,
                "available_accounts": len(self._available_accounts),
                "in_use_accounts": len(self._in_use_accounts),
                "available_list": list(self._available_accounts),
                "in_use_list": list(self._in_use_accounts),
            }

    def setup_all_accounts(
        self, json_path: str = "default_testing_environment.json"
    ) -> Dict[str, Any]:
        """Setup default emails for all accounts in the pool

        This method initializes each email account with the default set of emails
        by creating an EmailClient for each account and calling setup_inbox_with_defaults().

        Args:
            json_path: Path to JSON file containing default emails

        Returns:
            Dictionary with setup results:
            {
                "total_accounts": int,
                "successful": int,
                "failed": int,
                "details": {account: "success"|"error: message", ...}
            }

        Raises:
            EmailAccountPoolError: If any account fails to setup
        """
        from .email_client import EmailClient

        results = {
            "total_accounts": self.account_count,
            "successful": 0,
            "failed": 0,
            "details": {},
        }

        for username in self._all_accounts:
            try:
                # Create config for this account
                account_config = replace(self.base_config, test_user=username)

                # Create email client and setup inbox
                email_client = EmailClient(account_config)

                # Connect and setup
                with email_client:
                    emails_sent = email_client.setup_inbox_with_defaults(json_path)
                    results["details"][username] = f"success ({emails_sent} emails)"
                    results["successful"] += 1

            except Exception as e:
                error_msg = f"error: {str(e)}"
                results["details"][username] = error_msg
                results["failed"] += 1

        # If any account failed, raise an error
        if results["failed"] > 0:
            failed_accounts = [
                acc
                for acc, status in results["details"].items()
                if status.startswith("error:")
            ]
            raise EmailAccountPoolError(
                f"Failed to setup {results['failed']}/{results['total_accounts']} accounts: "
                f"{', '.join(failed_accounts)}"
            )

        return results

    def verify_all_accounts(self) -> Tuple[bool, str]:
        """Verify connectivity and authentication for all accounts in the pool

        Tests both SMTP connectivity and IMAP authentication for each account.

        Returns:
            Tuple of (success: bool, message: str)
        """
        failed_accounts = []

        for username in self._all_accounts:
            # Test SMTP connectivity (same for all accounts)
            try:
                with socket.create_connection(
                    (self.base_config.host, self.base_config.smtp_port), timeout=5
                ):
                    pass
            except Exception as e:
                return False, f"SMTP connection failed for {username}: {e}"

            # Test IMAP authentication (account-specific)
            try:
                with imaplib.IMAP4(
                    self.base_config.host, self.base_config.imap_port
                ) as imap:
                    imap.login(username, self.base_config.test_password)
                    # Just login, don't select any mailbox
            except Exception as e:
                failed_accounts.append(f"{username}: {e}")

        if failed_accounts:
            return (
                False,
                f"IMAP authentication failed for accounts: {'; '.join(failed_accounts)}",
            )

        return True, f"All {self.account_count} email accounts verified successfully"

    def __repr__(self) -> str:
        """String representation of pool"""
        status = self.get_pool_status()
        return (
            f"EmailAccountPool(total={status['total_accounts']}, "
            f"available={status['available_accounts']}, "
            f"in_use={status['in_use_accounts']})"
        )
