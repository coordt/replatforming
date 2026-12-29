# ZZT network addresses

**Synthetic.** ZZT is a made-up application, so nobody could be asked.

Discovery found host names but no IP addresses, so the BSC engineer asked the Network team.
Asked 2027-01-12, answered 2027-01-14.
The addresses are from ranges reserved for documentation.

Each outbound connection that ZZT keeps has the same last octet in every environment, from `.10` upwards,
in `192.0.2.0/24` (`system`), `198.51.100.0/24` (`uat`) and `203.0.113.0/24` (`prod`).
[`current_state.yaml`](../current_state.yaml) has each one.

The OFSAA database is at `.50` in each range, on port 1521.
