# Optional: rules that need more logic than the YAML policies.
# Suraksha uses the stricter of this answer and the YAML answer.
package suraksha.authz

default decision := {"decision": "ALLOW", "reason": "No Rego rule matched", "policy_matched": null}

payment_tools := {"stripe_charge", "wire_transfer"}

decision := {
	"decision": "BLOCK",
	"reason": "Only billing agents may move money in production",
	"policy_matched": "billing_agents_only",
} if {
	input.tool_name in payment_tools
	input.context.environment == "production"
	not startswith(input.agent_id, "billing-")
}
