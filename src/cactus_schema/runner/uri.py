Initialise = "/initialise"
Start = "/start"
Finalize = "/finalize"
Status = "/status"
Health = "/health"
Request = "/request/{request_id}"
RequestList = "/requests"
Proceed = "/proceed"

# This should be hosted at the root path
CSIPAusWellKnown = "/.well-known/csipaus"
NextTest = "/next-test"

TestDefinition = "/test_definition"  # GET returns TestDefinition schema
ManualAction = "/manual_action"  # Allows external injection of action(s) - independent of YAML
