"""Manager module for coordinating apartment rental operations.

Provides the `Manager` class responsible for loading JSON datasets defined
in `Parameters`, validating data consistency, computing apartment and tenant
settlements, estimating taxes, verifying deposits, and generating event reports.
"""

from datetime import datetime

from src.models import (
    Apartment,
    ApartmentEvent,
    ApartmentSettlement,
    Bill,
    Parameters,
    Tenant,
    TenantBlacklistEntry,
    TenantSettlement,
    Transfer,
)


class Manager:
    """Central manager for apartment, tenant, billing, and event operations.

    Loads core domain records from JSON files upon initialization and exposes
    helper methods for validation, financial calculations, and reporting.

    Attributes:
    ----------
        parameters (Parameters): Configuration specifying input JSON file paths
            and transfer/refund amount thresholds.
        apartments (dict[str, Apartment]): Mapping of apartment keys to loaded
            `Apartment` objects.
        tenants (dict[str, Tenant]): Mapping of tenant keys to loaded `Tenant`
            objects.
        transfers (list[Transfer]): List of recorded financial transfers
            (payments, deposits, and refunds).
        bills (list[Bill]): List of utility or operating bills associated with
            apartments.
        tenants_blacklist (list[TenantBlacklistEntry]): List of blacklisted
            tenants together with reasons.
        apartment_events (list[ApartmentEvent]): List of apartment events or
            issues. Remains empty until `load_additional_data()` is called.
    """

    def __init__(self, parameters: Parameters):
        """Initialize the manager and load core datasets from JSON files.

        Note:
        ----
            Additional event data (`apartment_events`) is not loaded
            automatically. Call `load_additional_data()` before generating
            event reports.

        Args:
        ----
            parameters (Parameters): Configuration parameters containing JSON
                file paths and validation thresholds.

        Example:
        -------
            >>> from src.models import Parameters
            >>> from src.manager import Manager
            >>> manager = Manager(Parameters())
            >>> "apart-polanka" in manager.apartments
            True
        """
        self.parameters = parameters

        self.apartments = {}
        self.tenants = {}
        self.transfers = []
        self.bills = []
        self.tenants_blacklist = []
        self.apartment_events = []

        self.load_data()

    def load_data(self):
        """Load core datasets from JSON files specified in `self.parameters`.

        Populates `apartments`, `tenants`, `transfers`, `bills`, and
        `tenants_blacklist` using each model's `from_json_file()` loader.

        Raises:
        ------
            FileNotFoundError: If any configured JSON file does not exist.
            AssertionError: If a JSON file does not contain the expected top-level
                structure (dict or list).
        """
        self.apartments = Apartment.from_json_file(self.parameters.apartments_json_path)
        self.tenants = Tenant.from_json_file(self.parameters.tenants_json_path)
        self.transfers = Transfer.from_json_file(self.parameters.transfers_json_path)
        self.bills = Bill.from_json_file(self.parameters.bills_json_path)
        self.tenants_blacklist = TenantBlacklistEntry.from_json_file(
            self.parameters.tenants_blacklist_json_path,
        )

    def load_additional_data(self):
        """Load optional apartment event data from the configured JSON file.

        Populates `self.apartment_events`. Must be called before
        `generate_apartment_events_report()` if event records are expected.

        Raises:
        ------
            FileNotFoundError: If the configured events JSON file does not exist.
            AssertionError: If the JSON content is not a list of events.
        """
        self.apartment_events = ApartmentEvent.from_json_file(
            self.parameters.apartment_events_json_path,
        )

    def generate_apartment_events_report(
        self,
        apartment_key: str,
        only_unsolved: bool = True,
    ) -> list[ApartmentEvent]:
        """Generate a filtered list of events for a specific apartment.

        Note:
        ----
            Returns an empty list if `load_additional_data()` has not been
            called beforehand.

        Args:
        ----
            apartment_key (str): Unique key identifying the apartment in
                `self.apartments`.
            only_unsolved (bool, optional): If `True`, include only events with
                `solved=False`. If `False`, include both solved and unsolved
                events. Defaults to `True`.

        Returns:
        -------
            list[ApartmentEvent]: Events matching the apartment and filter.

        Raises:
        ------
            ValueError: If `apartment_key` does not exist in `self.apartments`.

        Example:
        -------
            >>> manager = Manager(Parameters())
            >>> manager.load_additional_data()
            >>> len(manager.generate_apartment_events_report("apart-polanka"))
            3
        """
        if apartment_key not in self.apartments:
            raise ValueError("Apartment key does not exist")
        return [
            event
            for event in self.apartment_events
            if event.apartment == apartment_key
            and (not event.solved or not only_unsolved)
        ]

    def check_tenants_apartment_keys(self) -> bool:
        """Verify that every tenant references an existing apartment key.

        Used as a referential integrity check between `self.tenants` and
        `self.apartments`.

        Returns:
        -------
            bool: `True` if all tenants reference valid keys in
                `self.apartments` (or if `self.tenants` is empty), otherwise
                `False`.
        """
        for tenant in self.tenants.values():
            if tenant.apartment not in self.apartments:
                return False
        return True

    def get_apartment(self, apartment_key: str) -> Apartment | None:
        """Retrieve an apartment by its unique key.

        Args:
        ----
            apartment_key (str): Key identifying the apartment.

        Returns:
        -------
            Apartment | None: The matching `Apartment` instance, or `None` if
                the key is not found.
        """
        return self.apartments.get(apartment_key, None)

    def get_apartment_costs(
        self,
        apartment_key: str,
        year: int = None,
        month: int = None,
    ) -> float | None:
        """Calculate total bill costs for an apartment with optional time filters.

        Sums `bill.amount_pln` across `self.bills` matching the apartment and
        optional `year` and/or `month`. If `month` is given without `year`, bills
        from that month are summed across all available years.

        Args:
        ----
            apartment_key (str): Key identifying the apartment.
            year (int, optional): Settlement year filter. Defaults to `None`
                (all years).
            month (int, optional): Settlement month filter (1–12). Defaults to
                `None` (all months).

        Returns:
        -------
            float | None: Total cost in PLN, `0.0` if the apartment exists but
                has no matching bills, or `None` if `apartment_key` does not
                exist in `self.apartments`.

        Raises:
        ------
            ValueError: If `month` is provided and falls outside 1–12.

        Example:
        -------
            >>> manager = Manager(Parameters())
            >>> manager.get_apartment_costs("apart-polanka", year=2025, month=1)
            910.0
        """
        if month is not None and (month < 1 or month > 12):
            raise ValueError("Month must be between 1 and 12")
        if apartment_key not in self.apartments:
            return None
        total_cost = 0.0
        for bill in self.bills:
            if (
                bill.apartment == apartment_key
                and (year is None or bill.settlement_year == year)
                and (month is None or bill.settlement_month == month)
            ):
                total_cost += bill.amount_pln
        return total_cost

    def get_settlement(
        self,
        apartment_key: str,
        year: int,
        month: int,
    ) -> ApartmentSettlement | None:
        """Build an apartment settlement for the specified billing period.

        Constructs the settlement key as `"{apartment_key}-{year}-{month}"` and
        populates `total_due_pln` using `get_apartment_costs()`.

        Note:
        ----
            Fields `total_transfers_pln` and `balance_pln` remain at their
            default value (`0.0`).

        Args:
        ----
            apartment_key (str): Key identifying the apartment.
            year (int): Settlement year.
            month (int): Settlement month (1–12).

        Returns:
        -------
            ApartmentSettlement | None: The created settlement object, or `None`
                if the apartment key does not exist.

        Raises:
        ------
            ValueError: If `month` is not between 1 and 12.
        """
        if month < 1 or month > 12:
            raise ValueError("Month must be between 1 and 12")
        if apartment_key not in self.apartments:
            return None
        total_cost = self.get_apartment_costs(apartment_key, year, month)
        if total_cost is None:
            return None

        return ApartmentSettlement(
            key=f"{apartment_key}-{year}-{month}",
            apartment=apartment_key,
            year=year,
            month=month,
            total_due_pln=total_cost,
        )

    def create_tenants_settlements(
        self,
        apartment_settlement: ApartmentSettlement,
    ) -> list[TenantSettlement] | None:
        """Split an apartment settlement equally among its assigned tenants.

        Note:
        ----
            Costs are divided evenly regardless of individual `rent_pln` values
            or agreement start/end dates. Fields `total_transfers_pln` and
            `balance_pln` remain at their default value (`0.0`).

        Args:
        ----
            apartment_settlement (ApartmentSettlement): Settlement summary for
                the target apartment and billing period.

        Returns:
        -------
            list[TenantSettlement] | None: Per-tenant settlement objects, an
                empty list if no tenants are assigned to the apartment, or
                `None` if the apartment key does not exist.

        Raises:
        ------
            ValueError: If `apartment_settlement.month` is not between 1 and 12.
        """
        if apartment_settlement.month < 1 or apartment_settlement.month > 12:
            raise ValueError("Month must be between 1 and 12")
        if apartment_settlement.apartment not in self.apartments:
            return None
        tenants_in_apartment = [
            tenant
            for tenant in self.tenants.values()
            if tenant.apartment == apartment_settlement.apartment
        ]
        if not tenants_in_apartment:
            return []

        return [
            TenantSettlement(
                tenant=tenant.name,
                apartment_settlement=apartment_settlement.key,
                month=apartment_settlement.month,
                year=apartment_settlement.year,
                total_due_pln=apartment_settlement.total_due_pln
                / len(tenants_in_apartment),
            )
            for tenant in tenants_in_apartment
        ]

    def get_debtors(self, apartment_key: str, year: int, month: int) -> list[str]:
        """Return names of tenants who underpaid for a given apartment and period.

        Compares each tenant's equal share of apartment costs against the sum of
        their transfers settled in the specified `year` and `month`.

        Note:
        ----
            Limitations of the current implementation:
            - Does not guard against a missing `apartment_key` (`get_settlement`
              returns `None`, which later raises `AttributeError`).
            - Matches transfers by tenant display `name` instead of key, which
              may collide for tenants sharing the same name.
            - Sums all transfers in the period regardless of `transfer.type`.

        Args:
        ----
            apartment_key (str): Key identifying an existing apartment.
            year (int): Settlement year.
            month (int): Settlement month (1–12).

        Returns:
        -------
            list[str]: Names of tenants whose total paid amount is strictly less
                than their `total_due_pln`.

        Raises:
        ------
            ValueError: If `month` is not between 1 and 12.
            KeyError: If a transfer references a tenant key not present in
                `self.tenants`.

        Example:
        -------
            >>> manager = Manager(Parameters())
            >>> manager.get_debtors("apart-polanka", year=2025, month=1)
            []
            >>> manager.get_debtors("apart-polanka", year=2025, month=2)
            ['Jan Nowak', 'Adam Kowalski', 'Ewa Adamska']
        """
        if month < 1 or month > 12:
            raise ValueError("Month must be between 1 and 12")
        output = []
        settlement = self.get_settlement(apartment_key, year, month)
        tenant_settlements = self.create_tenants_settlements(settlement)

        for tenant_settlement in tenant_settlements:
            tenant_transfers = [
                transfer
                for transfer in self.transfers
                if self.tenants[transfer.tenant].name == tenant_settlement.tenant
                and transfer.settlement_year == year
                and transfer.settlement_month == month
            ]
            total_paid = sum(
                transfer.amount_pln
                for transfer in tenant_transfers
                if transfer.settlement_year == year
                and transfer.settlement_month == month
            )
            if total_paid < tenant_settlement.total_due_pln:
                output.append(tenant_settlement.tenant)
        return output

    def calculate_tax(self, year: int, month: int, tax_rate: float) -> float:
        """Calculate rounded tax based on total transfers for a billing period.

        Note:
        ----
            Includes all transfers settled in `year` and `month` regardless of
            `transfer.type` (e.g., deposits or refunds) and does not validate the
            month range or tax rate bounds.

        Args:
        ----
            year (int): Settlement year.
            month (int): Settlement month.
            tax_rate (float): Tax rate expressed as a decimal fraction (for
                example, `0.085` for 8.5%).

        Returns:
        -------
            float: Tax amount in PLN rounded to the nearest whole unit.

        Example:
        -------
            >>> manager = Manager(Parameters())
            >>> manager.calculate_tax(year=2025, month=1, tax_rate=0.085)
            638.0
        """
        total_income = sum(
            transfer.amount_pln
            for transfer in self.transfers
            if transfer.settlement_year == year and transfer.settlement_month == month
        )
        return round(total_income * tax_rate, 0)

    def check_deposits(self) -> float:
        """Compute the difference between collected and expected tenant deposits.

        Note:
        ----
            Matches deposit transfers (`transfer.type == "deposit"`) by tenant
            display `name` rather than tenant key, so duplicate names may lead
            to double counting.

        Returns:
        -------
            float: Surplus or shortfall in PLN (`total_deposits - total_due`).
                `0.0` indicates collected deposits exactly match expected sums.

        Raises:
        ------
            KeyError: If a transfer references a tenant key missing from
                `self.tenants`.
        """
        total_deposits = 0.0
        total_due = 0.0
        for _, tenant in self.tenants.items():
            total_deposits += sum(
                transfer.amount_pln
                for transfer in self.transfers
                if self.tenants[transfer.tenant].name == tenant.name
                and transfer.type == "deposit"
            )
            total_due += tenant.deposit_pln

        return total_deposits - total_due

    def get_annual_balance(self, year: int) -> float:
        """Calculate the annual financial balance from transfers and bills.

        Note:
        ----
            Sums all transfers settled in `year` regardless of `transfer.type`
            (including deposits and negative refunds).

        Args:
        ----
            year (int): The year for which to calculate the balance.

        Returns:
        -------
            float: The annual balance in PLN (`total_income - total_due`).

        Example:
        -------
            >>> manager = Manager(Parameters())
            >>> manager.get_annual_balance(year=2025)
            6490.0
        """
        total_income = sum(
            transfer.amount_pln
            for transfer in self.transfers
            if transfer.settlement_year == year
        )
        total_due = sum(
            bill.amount_pln for bill in self.bills if bill.settlement_year == year
        )
        return total_income - total_due

    def has_any_bills(self, apartment_key: str, year: int, month: int) -> bool:
        """Check whether at least one bill exists for an apartment and period.

        Args:
        ----
            apartment_key (str): Key identifying the apartment.
            year (int): Settlement year.
            month (int): Settlement month (1–12).

        Returns:
        -------
            bool: `True` if at least one matching bill is present, `False`
                otherwise.

        Raises:
        ------
            ValueError: If `month` is not between 1 and 12, or if
                `apartment_key` does not exist in `self.apartments`.
        """
        if month < 1 or month > 12:
            raise ValueError("Month must be between 1 and 12")
        if apartment_key not in self.apartments:
            raise ValueError("Apartment key does not exist")
        return any(
            bill
            for bill in self.bills
            if bill.apartment == apartment_key
            and bill.settlement_year == year
            and bill.settlement_month == month
        )

    def check_transfers_amount_range(self) -> bool:
        """Validate that all transfer amounts stay within configured limits.

        Checks each transfer against the interval
        `[-self.parameters.max_refund_pln, self.parameters.max_transfer_pln]` to
        catch anomalous payments or refunds.

        Returns:
        -------
            bool: `True` if all transfers are within bounds (or if there are no
                transfers), `False` otherwise.
        """
        for transfer in self.transfers:
            if (
                transfer.amount_pln > self.parameters.max_transfer_pln
                or transfer.amount_pln < -self.parameters.max_refund_pln
            ):
                return False
        return True

    def check_tenant_blacklist(self, tenant_name: str) -> bool:
        """Check whether a tenant appears on the blacklist.

        Performs an exact, case-sensitive match against `entry.tenant` in
        `self.tenants_blacklist`.

        Args:
        ----
            tenant_name (str): Full name of the tenant to check.

        Returns:
        -------
            bool: `True` if the tenant name is on the blacklist, `False`
                otherwise.

        Example:
        -------
            >>> manager = Manager(Parameters())
            >>> manager.check_tenant_blacklist("Jan Nowak")
            True
        """
        return any(
            entry for entry in self.tenants_blacklist if entry.tenant == tenant_name
        )

    def check_transfers_tenant(self) -> bool:
        """Validate transfer tenant references and agreement year bounds.

        Verifies that each transfer references an existing tenant key in
        `self.tenants`. When both `settlement_year` and `settlement_month` are
        set, also ensures that `settlement_year` falls within the tenant's
        agreement start and end years.

        Note:
        ----
            Only calendar years (`year`) are compared—months and days within the
            agreement dates are ignored. Transfers missing either
            `settlement_year` or `settlement_month` skip the date check.

        Returns:
        -------
            bool: `True` if all transfers pass validation, `False` otherwise.

        Raises:
        ------
            ValueError: If a tenant's agreement date string is not formatted as
                `YYYY-MM-DD`.
        """
        for transfer in self.transfers:
            if transfer.tenant not in self.tenants:
                return False
            if (
                transfer.settlement_year is not None
                and transfer.settlement_month is not None
            ):
                agreement_from = self.tenants[transfer.tenant].date_agreement_from
                agreement_from = datetime.strptime(agreement_from, "%Y-%m-%d").date()
                agreement_to = self.tenants[transfer.tenant].date_agreement_to
                agreement_to = datetime.strptime(agreement_to, "%Y-%m-%d").date()
                if (transfer.settlement_year < agreement_from.year) or (
                    transfer.settlement_year > agreement_to.year
                ):
                    return False

        return True