"""Data models for the apartment management system.

Defines Pydantic models representing configuration parameters, domain entities
(apartments, rooms, tenants, transfers, bills, events), and settlement outputs,
along with JSON deserialization helpers.
"""

import json
from typing import Dict, List

from pydantic import BaseModel


class Parameters(BaseModel):
    """Configuration parameters for the apartment management system.

    Centralizes paths to input JSON data files and threshold values used for
    transfer validation.

    Attributes:
    ----------
        apartments_json_path (str): Path to the JSON file containing apartment
            definitions. Defaults to `"data/apartments.json"`.
        tenants_json_path (str): Path to the JSON file containing tenant
            records. Defaults to `"data/tenants.json"`.
        transfers_json_path (str): Path to the JSON file containing financial
            transfers. Defaults to `"data/transfers.json"`.
        bills_json_path (str): Path to the JSON file containing apartment bills.
            Defaults to `"data/bills.json"`.
        tenants_blacklist_json_path (str): Path to the JSON file containing
            blacklisted tenants. Defaults to `"data/tenants_blacklist.json"`.
        apartment_events_json_path (str): Path to the JSON file containing
            apartment events. Defaults to `"data/apartment_events.json"`.
        max_transfer_pln (float): Maximum allowed positive transfer amount in
            PLN. Defaults to `4500.0`.
        max_refund_pln (float): Maximum allowed refund magnitude in PLN (used as
            a negative lower bound `-max_refund_pln`). Defaults to `2500.0`.
    """

    apartments_json_path: str = "data/apartments.json"
    tenants_json_path: str = "data/tenants.json"
    transfers_json_path: str = "data/transfers.json"
    bills_json_path: str = "data/bills.json"
    tenants_blacklist_json_path: str = "data/tenants_blacklist.json"
    apartment_events_json_path: str = "data/apartment_events.json"

    max_transfer_pln: float = 4500.0
    max_refund_pln: float = 2500.0


class Room(BaseModel):
    """Model representing a single room inside an apartment.

    Attributes:
    ----------
        name (str): Name or label of the room.
        area_m2 (float): Floor area of the room in square meters.
    """

    name: str
    area_m2: float


class Apartment(BaseModel):
    """Model representing an apartment and its room breakdown.

    Attributes:
    ----------
        key (str): Unique identifier of the apartment.
        name (str): Human-readable name of the apartment.
        location (str): Location or address of the apartment.
        area_m2 (float): Total floor area of the apartment in square meters.
        rooms (Dict[str, Room]): Mapping of room keys to `Room` instances.
    """

    key: str
    name: str
    location: str
    area_m2: float
    rooms: Dict[str, Room]

    @staticmethod
    def from_json_file(file_path: str) -> Dict[str, "Apartment"]:
        """Load apartments from a JSON file keyed by apartment identifier.

        Args:
        ----
            file_path (str): Path to the UTF-8 encoded JSON file.

        Returns:
        -------
            Dict[str, Apartment]: Mapping of apartment keys to `Apartment`
                instances.

        Raises:
        ------
            FileNotFoundError: If `file_path` does not exist.
            AssertionError: If the root JSON value is not a dictionary.

        Example:
        -------
            >>> apartments = Apartment.from_json_file("data/apartments.json")
            >>> list(apartments.keys())
            ['apart-polanka']
        """
        data = None
        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)
        assert isinstance(data, dict), "Expected a dictionary of apartments"
        return {key: Apartment(**apartment) for key, apartment in data.items()}


class Tenant(BaseModel):
    """Model representing a tenant and their rental agreement details.

    Attributes:
    ----------
        name (str): Full name of the tenant.
        apartment (str): Key of the apartment rented by the tenant.
        room (str): Key or name of the assigned room.
        rent_pln (float): Monthly rent amount in PLN.
        deposit_pln (float): Required security deposit amount in PLN.
        date_agreement_from (str): Agreement start date (`YYYY-MM-DD`).
        date_agreement_to (str): Agreement end date (`YYYY-MM-DD`).
    """

    name: str
    apartment: str
    room: str
    rent_pln: float
    deposit_pln: float
    date_agreement_from: str
    date_agreement_to: str

    @staticmethod
    def from_json_file(file_path: str) -> Dict[str, "Tenant"]:
        """Load tenants from a JSON file keyed by tenant identifier.

        Args:
        ----
            file_path (str): Path to the UTF-8 encoded JSON file.

        Returns:
        -------
            Dict[str, Tenant]: Mapping of tenant keys to `Tenant` instances.

        Raises:
        ------
            FileNotFoundError: If `file_path` does not exist.
            AssertionError: If the root JSON value is not a dictionary.
        """
        data = None
        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)
        assert isinstance(data, dict), "Expected a dictionary of tenants"
        return {key: Tenant(**tenant) for key, tenant in data.items()}


class TenantBlacklistEntry(BaseModel):
    """Model representing a tenant blacklist record.

    Attributes:
    ----------
        tenant (str): Full name of the blacklisted tenant.
        reason (str): Reason explaining why the tenant was blacklisted.
    """

    tenant: str
    reason: str

    @staticmethod
    def from_json_file(file_path: str) -> List["TenantBlacklistEntry"]:
        """Load tenant blacklist entries from a JSON file.

        Args:
        ----
            file_path (str): Path to the UTF-8 encoded JSON file.

        Returns:
        -------
            List[TenantBlacklistEntry]: List of blacklist entry instances.

        Raises:
        ------
            FileNotFoundError: If `file_path` does not exist.
            AssertionError: If the root JSON value is not a list.
        """
        data = None
        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)
        assert isinstance(data, list), "Expected a list of blacklist entries"
        return [TenantBlacklistEntry(**entry) for entry in data]


class Transfer(BaseModel):
    """Model representing a financial transaction made by or to a tenant.

    Attributes:
    ----------
        amount_pln (float): Transaction amount in PLN (positive for incoming
            payments, negative for refunds).
        date (str): Transaction date.
        settlement_year (int | None): Settlement year assigned to the transfer,
            or `None` if unassigned.
        settlement_month (int | None): Settlement month (1–12) assigned to the
            transfer, or `None` if unassigned.
        tenant (str): Tenant key referencing `Manager.tenants`.
        type (str | None): Optional transfer category (e.g., `"deposit"`).
            Defaults to `None`.
    """

    amount_pln: float
    date: str
    settlement_year: int | None
    settlement_month: int | None
    tenant: str
    type: str | None = None

    @staticmethod
    def from_json_file(file_path: str) -> List["Transfer"]:
        """Load transfer records from a JSON file.

        Args:
        ----
            file_path (str): Path to the UTF-8 encoded JSON file.

        Returns:
        -------
            List[Transfer]: List of parsed `Transfer` instances.

        Raises:
        ------
            FileNotFoundError: If `file_path` does not exist.
            AssertionError: If the root JSON value is not a list.
        """
        data = None
        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)
        assert isinstance(data, list), "Expected a list of transfers"
        return [Transfer(**transfer) for transfer in data]


class Bill(BaseModel):
    """Model representing a bill associated with an apartment.

    Attributes:
    ----------
        amount_pln (float): Bill amount in PLN.
        date_due (str): Payment due date.
        apartment (str): Key of the apartment associated with the bill.
        settlement_year (int): Settlement year of the bill.
        settlement_month (int): Settlement month (1–12) of the bill.
        type (str): Category or type of the bill.
    """

    amount_pln: float
    date_due: str
    apartment: str
    settlement_year: int
    settlement_month: int
    type: str

    @staticmethod
    def from_json_file(file_path: str) -> List["Bill"]:
        """Load bill records from a JSON file.

        Args:
        ----
            file_path (str): Path to the UTF-8 encoded JSON file.

        Returns:
        -------
            List[Bill]: List of parsed `Bill` instances.

        Raises:
        ------
            FileNotFoundError: If `file_path` does not exist.
            AssertionError: If the root JSON value is not a list.
        """
        data = None
        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)
        assert isinstance(data, list), "Expected a list of bills"
        return [Bill(**bill) for bill in data]


class ApartmentSettlement(BaseModel):
    """Model representing the monthly financial summary for an apartment.

    Attributes:
    ----------
        key (str): Unique settlement identifier (typically formatted as
            `"{apartment}-{year}-{month}"`).
        apartment (str): Key of the apartment being settled.
        month (int): Settlement month (1–12).
        year (int): Settlement year.
        total_due_pln (float): Total bill amount due for the apartment in PLN.
        total_transfers_pln (float): Total transfers credited to the settlement
            in PLN. Defaults to `0.0`.
        balance_pln (float): Resulting settlement balance in PLN. Defaults to
            `0.0`.
    """

    key: str
    apartment: str
    month: int
    year: int
    total_due_pln: float
    total_transfers_pln: float = 0.0
    balance_pln: float = 0.0


class TenantSettlement(BaseModel):
    """Model representing the monthly financial summary for a tenant.

    Attributes:
    ----------
        tenant (str): Full name of the tenant.
        apartment_settlement (str): Key referencing the parent
            `ApartmentSettlement`.
        month (int): Settlement month (1–12).
        year (int): Settlement year.
        total_due_pln (float): Amount due from the tenant in PLN.
        total_transfers_pln (float): Total transfers paid by the tenant in PLN.
            Defaults to `0.0`.
        balance_pln (float): Resulting tenant balance in PLN. Defaults to `0.0`.
    """

    tenant: str
    apartment_settlement: str
    month: int
    year: int
    total_due_pln: float
    total_transfers_pln: float = 0.0
    balance_pln: float = 0.0


class ApartmentEvent(BaseModel):
    """Model representing an event or issue related to an apartment.

    Attributes:
    ----------
        date (str): Date when the event occurred or was reported.
        apartment (str): Key of the related apartment.
        amount_pln (float | None): Optional financial amount associated with the
            event in PLN. Defaults to `None`.
        tenant (str | None): Optional tenant linked to the event. Defaults to
            `None`.
        description (str): Description of the event or issue.
        solved (bool): Indicates whether the event has been resolved. Defaults
            to `False`.
    """

    date: str
    apartment: str
    amount_pln: float | None = None
    tenant: str | None = None
    description: str
    solved: bool = False

    @staticmethod
    def from_json_file(file_path: str) -> List["ApartmentEvent"]:
        """Load apartment events from a JSON file.

        Args:
        ----
            file_path (str): Path to the UTF-8 encoded JSON file.

        Returns:
        -------
            List[ApartmentEvent]: List of parsed `ApartmentEvent` instances.

        Raises:
        ------
            FileNotFoundError: If `file_path` does not exist.
            AssertionError: If the root JSON value is not a list.
        """
        data = None
        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)
        assert isinstance(data, list), "Expected a list of apartment events"
        return [ApartmentEvent(**event) for event in data]