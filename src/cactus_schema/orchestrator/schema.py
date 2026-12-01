from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum, auto

from cactus_schema.common import FastAPICompatibleWizard
from cactus_schema.runner.schema import WarningEntry

HEADER_USER_NAME = "CACTUS-User-Name"
HEADER_TEST_ID = "CACTUS-Test-Id"
HEADER_RUN_ID = "CACTUS-Run-Id"
HEADER_GROUP_ID = "CACTUS-Group-Id"
HEADER_GROUP_NAME = "CACTUS-Group-Name"


class RunStatusResponse(StrEnum):
    initialised = auto()
    started = auto()
    finalised = auto()
    provisioning = auto()
    skipped = auto()


@dataclass
class Pagination[PaginatedType]:
    total_pages: int
    total_items: int
    page_size: int
    current_page: int
    prev_page: int | None
    next_page: int | None

    items: list[PaginatedType]


@dataclass
class InitRunRequest(FastAPICompatibleWizard):
    test_procedure_id: str | None = None  # Single test (for backwards compatibility only, use test_procedure_ids)
    test_procedure_ids: list[str] | None = None  # List of tests (playlist if >1)
    start_index: int | None = None  # 0-based index to start execution from (for playlists)
    sandbox_yaml: str | None = None  # If set - this will be a sandbox run using this test - other fields must be None


@dataclass
class PlaylistRunInfo(FastAPICompatibleWizard):
    """Summary info for a run within a playlist"""

    run_id: int
    test_procedure_id: str
    status: RunStatusResponse


@dataclass
class StartRunResponse(FastAPICompatibleWizard):
    test_url: str


@dataclass
class InitRunResponse(StartRunResponse):
    run_id: int
    playlist_execution_id: str | None = None  # Set if this is a playlist
    playlist_runs: list[PlaylistRunInfo] | None = None  # All runs in playlist order


@dataclass
class RunResponse(FastAPICompatibleWizard):
    run_id: int
    test_procedure_id: str
    test_url: str
    status: RunStatusResponse
    all_criteria_met: bool | None  # Whether this run has been assessed as successful or not (None means unknown)
    created_at: datetime
    finalised_at: datetime | None
    is_device_cert: bool  # Whether this run was initialised with the device cert or aggregator cert
    has_artifacts: bool  # Whether run has artifacts available (False if not finalized or failure during finalization)
    playlist_execution_id: str | None = None  # Set if this run is part of a playlist
    playlist_order: int | None = None  # 0-based position in playlist
    playlist_runs: list[PlaylistRunInfo] | None = None  # All runs in playlist with status
    classes: list[str] | None = None  # Compliance classes for this run's test procedure
    immediate_start: bool = False  # True if the test procedure has no pre-start phase
    run_group_id: int | None = None  # The run group this run belongs to
    # Warnings raised during the run. None means unknown/not yet finalised; [] means finalised, clean.
    # Deduped by type at emission (see WarningEntry), so this stays small - safe to send on every response.
    warnings: list[WarningEntry] | None = None
    # The certificate this run was created with (inherited from the run group at creation). None if that certificate
    # has since been deleted.
    certificate_id: int | None = None
    is_sandbox: bool = False  # If True - this is a "sandbox" run, not valid for compliance but supports sandbox actions


@dataclass
class UpdatePlaylistRequest(FastAPICompatibleWizard):
    """The desired upcoming (not-yet-run) tail of an executing playlist, in order. The existing upcoming
    runs are deleted and recreated from this list; completed/active runs are unaffected."""

    test_procedure_ids: list[str]
    expected_active_run_id: int  # Run id the caller believes is active - mismatch means the playlist advanced (409)


@dataclass
class UpdatePlaylistResponse(FastAPICompatibleWizard):
    playlist_runs: list[PlaylistRunInfo]  # The full playlist, in order, after the update


@dataclass
class RunArtifactMultipleRequest(FastAPICompatibleWizard):
    run_ids: list[int]


@dataclass
class RunGroupRequest(FastAPICompatibleWizard):
    csip_aus_version: str
    is_static_uri: bool


@dataclass
class CertificateRequest(FastAPICompatibleWizard):
    """Generates a brand new certificate (owned by the requesting user)"""

    name: str  # descriptive name
    is_device_cert: bool  # If True - generate a device certificate. Otherwise an aggregator certificate


@dataclass
class CertificateResponse(FastAPICompatibleWizard):
    certificate_id: int
    name: str
    is_device_cert: bool
    created_at: datetime  # When this certificate record was first created
    generated_at: datetime  # When the certificate was most recently (re)generated
    expires_at: datetime  # The not_valid_after of the current certificate
    generation: int  # Incremented every time this certificate is regenerated
    run_group_ids: list[int]  # The RunGroups that this certificate is currently assigned to


@dataclass
class RunGroupCertificateAssignRequest(FastAPICompatibleWizard):
    certificate_id: int  # The certificate to assign to the RunGroup (replacing any existing assignment)


@dataclass
class RunGroupUpdateRequest(FastAPICompatibleWizard):
    """NOTE - this is explicitly NOT allowing updates on csip-aus version - it has too many weird considerations and
    realistically, a user should just create a new group if they want to test against a new version (there is no
    practical need to allow migrating legacy version test runs to a newer version)"""

    name: str | None  # If non null - update the RunGroup receiving this request
    is_static_uri: bool | None  # If non null - update the RunGroup receiving this request


@dataclass
class RunGroupResponse(FastAPICompatibleWizard):
    run_group_id: int
    name: str
    csip_aus_version: str
    created_at: datetime

    is_static_uri: bool
    static_uri: str | None  # What the static URI will be for this user (readonly and only set if is_static_uri is True)

    # Details of the assigned certificate (all None if no certificate is assigned)
    assigned_certificate_id: int | None
    certificate_name: str | None
    is_device_cert: bool | None
    certificate_created_at: datetime | None  # When the assigned certificate was most recently (re)generated

    total_runs: int  # How many runs live underneath this group


@dataclass
class UserWithRunGroupsResponse(FastAPICompatibleWizard):
    """Represents a user with all their associated run groups"""

    user_id: int
    subject_id: str
    name: str | None
    run_groups: list[RunGroupResponse]


@dataclass
class CSIPAusVersionResponse(FastAPICompatibleWizard):
    """Represents the various CSIP-Aus versions available for testing"""

    version: str  # Derived from the cactus_test_definitions.CSIPAusVersion enum


@dataclass
class DeployReleaseResponse(FastAPICompatibleWizard):
    """A single record of a cactus-deploy release being deployed to this environment. Append only - a rollback
    appends a new record with the older tag, so ordering is by created_at, not by release_tag."""

    release_tag: str  # The image tag of the deployed cactus-orchestrator, eg "177"
    created_at: datetime  # When this release was deployed


@dataclass
class TestProcedureResponse(FastAPICompatibleWizard):
    __test__ = False
    test_procedure_id: str
    description: str
    category: str
    classes: list[str]
    target_versions: list[str]  # Derived from the cactus_test_definitions.CSIPAusVersion enum


@dataclass
class TestProcedureRunSummaryResponse(FastAPICompatibleWizard):
    __test__ = False
    test_procedure_id: str
    description: str
    category: str
    classes: list[str] | None
    run_count: int  # Count of runs for this test procedure
    latest_all_criteria_met: bool | None  # Value for all_criteria_met of the most recent Run
    latest_run_status: int | None  # RunStatus of the most recent Run
    latest_run_id: int | None  # run_id of the most recent Run
    latest_run_timestamp: datetime | None  # timestamp of the most recent Run
    immediate_start: bool = False  # True if test has no pre-start phase


@dataclass
class AdminStatsResponse(FastAPICompatibleWizard):
    total_runs: int
    max_run_id: int
    total_passed: int
    total_failed: int
    total_users: int
    total_run_groups: int
    version_counts: dict[str, int]  # csip_aus_version -> count
    runs_per_week: dict[str, int]  # "2026-W07" -> count
    runs_per_user: dict[str, int]  # user_name -> count
    procedures: list[dict]  # top 20, each a plain dict


@dataclass
class UserConfigurationRequest(FastAPICompatibleWizard):
    subscription_domain: str | None  # What domain will outgoing notifications be scoped to? If None - no update
    pen: int | None


@dataclass
class UserUpdateRequest(FastAPICompatibleWizard):
    user_name: str


@dataclass
class UserConfigurationResponse(FastAPICompatibleWizard):
    subscription_domain: str  # What domain will outgoing notifications be scoped to? Empty string = no value configured
    pen: int


@dataclass
class ComplianceRequestRequest(FastAPICompatibleWizard):
    csip_aus_version: str
    cactus_version: str
    witnessed_at: datetime
    classes: set[str]
    runs: set[int]
    der_brand: str
    der_oem: str
    der_series: str
    der_cec_listed_models: str
    der_unlisted_models: str
    der_white_labelled_models: str
    software_client_type: str
    software_client_name: str
    software_client_versions: str
    onsite_hardware_details: str


@dataclass
class ComplianceRequestResponse(FastAPICompatibleWizard):
    compliance_request_id: int
    created_at: datetime
    created_by: int
    updated_at: datetime
    updated_by: int
    status: int
    classes: set[str]
    runs: set[int]
    csip_aus_version: str
    cactus_version: str
    witnessed_at: datetime
    der_brand: str
    der_oem: str
    der_series: str
    der_cec_listed_models: str
    der_unlisted_models: str
    der_white_labelled_models: str
    software_client_type: str
    software_client_name: str
    software_client_versions: str
    onsite_hardware_details: str


@dataclass
class ComplianceRequestUser(FastAPICompatibleWizard):
    user_id: int
    subject_id: str
    issuer_id: str
    user_name: str | None


@dataclass
class AdminComplianceRequestResponse(FastAPICompatibleWizard):
    compliance_request_id: int
    created_at: datetime
    created_by: int
    created_by_user: ComplianceRequestUser
    updated_at: datetime
    updated_by: int
    updated_by_user: ComplianceRequestUser
    status: int
    classes: set[str]
    runs: set[int]
    csip_aus_version: str
    cactus_version: str
    witnessed_at: datetime
    der_brand: str
    der_oem: str
    der_series: str
    der_cec_listed_models: str
    der_unlisted_models: str
    der_white_labelled_models: str
    software_client_type: str
    software_client_name: str
    software_client_versions: str
    onsite_hardware_details: str


@dataclass
class ComplianceRequestUpdateRequest(FastAPICompatibleWizard):
    status: int | None = None
    classes: set[str] | None = None
    runs: set[int] | None = None
    csip_aus_version: str | None = None
    cactus_version: str | None = None
    witnessed_at: datetime | None = None
    der_brand: str | None = None
    der_oem: str | None = None
    der_series: str | None = None
    der_cec_listed_models: str | None = None
    der_unlisted_models: str | None = None
    der_white_labelled_models: str | None = None
    software_client_type: str | None = None
    software_client_name: str | None = None
    software_client_versions: str | None = None
    onsite_hardware_details: str | None = None


@dataclass
class RunTestProcedureResponse(FastAPICompatibleWizard):
    """Details on the test procedure that underpins a specific run"""

    test_procedure_id: str
    yaml_definition: str
