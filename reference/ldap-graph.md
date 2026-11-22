# LDAP to Microsoft Graph implementation reference

Implementation material for `transform-ldap.md`.
For choosing a disposition per attribute
(token claim, directory lookup, not needed),
use [ldap-entra-reference.md](../../../../docs/agents/ldap-entra-reference.md).

## Property mapping

Graph `/users` queries tenant users, not an LDAP base DN.
Each row with a parity caution is a potential **conflict** under the mimic rule.

| LDAP | Graph v1.0 | Parity caution |
| --- | --- | --- |
| `sAMAccountName` | `onPremisesSamAccountName` | Populated only for users synced by Entra Connect; null for cloud-only users. Not `userPrincipalName` or `mailNickname`. |
| `cn` | `displayName` | Not guaranteed equal to AD common name. Conflict when exact `cn` values or `cn` searches are consumed. |
| `givenName`, `sn`, `mail` | `givenName`, `surname`, `mail` | Match existing defaults for missing values. |
| `telephoneNumber` | `businessPhones` (collection) | Single value versus collection: conflict unless the consumed outcome is reproducible. |
| `mobile` | `mobilePhone` | |
| `mailNickname`, `department` | same names | Not in the default result set; `$select` them. |
| Entry DN | `onPremisesDistinguishedName` | Synced users only; may be null. Conflict when an exclusion or scope rule depends on it. |
| Base DN / search scope | none (tenant-wide) | Conflict when the base DN restricts results. |
| `memberOf` | `/users/{id}/memberOf` | Relationship, separate call and permission. Select only when consumed. |

LDAP attribute names are case-insensitive; existing mapper code may read them case-sensitively.
Compare actual returned keys when establishing current behavior.

## Permissions

| Selected properties | Least-privilege application permission |
| --- | --- |
| `id`, `displayName`, `givenName`, `surname`, `mail`, `userPrincipalName` only | `User.ReadBasic.All` |
| Any other property (`department`, `mailNickname`, phones, `onPremises*`) | `User.Read.All` |

`Directory.Read.All` and any write permission exceed lookup needs.
For a managed identity, the app role is assigned to its service principal
(Graph app ID `00000003-0000-0000-c000-000000000000`), not to an Azure resource ID.
See [list users permissions](https://learn.microsoft.com/en-us/graph/api/user-list?view=graph-rest-1.0)
and [permissions reference](https://learn.microsoft.com/en-us/graph/permissions-reference).

## Query rules

- `onPremisesSamAccountName` `eq` and `startswith` require advanced queries:
  header `ConsistencyLevel: eventual` plus `$count=true` on every request and every page.
  `displayName`, `surname`, and `department` `startswith` work without them.
  See [advanced queries](https://learn.microsoft.com/en-us/graph/aad-advanced-queries#user-properties).
- Advanced-query results are eventually consistent and can lag directory updates: report this as a known difference.
- `$expand` cannot be combined with advanced queries.
  `/users` does not support `$skip`.
- `$top` maps an LDAP count limit.
  A present `@odata.nextLink` means more results exist:
  follow it only where current behavior reads beyond the first page.
- `@odata.nextLink` is an opaque absolute URL: follow it verbatim, never rebuild or re-encode it.
  See [paging](https://learn.microsoft.com/en-us/graph/paging).
- 429 and 503 carry `Retry-After` seconds; see [throttling](https://learn.microsoft.com/en-us/graph/throttling).

## Credentials

One explicit production `TokenCredential` per application, scope `https://graph.microsoft.com/.default`:

| Host | Credential |
| --- | --- |
| AKS / CAKS with Workload Identity (webhook injects `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_FEDERATED_TOKEN_FILE`) | `new WorkloadIdentityCredentialBuilder().build()` |
| Azure Container Apps, system-assigned identity | `new ManagedIdentityCredentialBuilder().build()` |
| Azure Container Apps, user-assigned identity | `new ManagedIdentityCredentialBuilder().clientId(<setting>).build()` |

For sovereign clouds, the authority, Graph host, and scope come from settings, not the public-cloud constants.
Use the pod's workload identity, never the cluster or kubelet identity.
See
[Azure Identity for Java](https://learn.microsoft.com/en-us/java/api/overview/azure/identity-readme?view=azure-java-stable)
and [AKS Workload ID](https://learn.microsoft.com/en-us/azure/aks/workload-identity-deploy-cluster).

## Snippets

Adapt to the repository's Java version and HTTP client.

Filter literal and URL encoding (Java 8 compatible):

```java
static String literal(String input) {
    return input.replace("'", "''");
}

static String encode(String filter) throws UnsupportedEncodingException {
    return URLEncoder.encode(filter, "UTF-8").replace("+", "%20");
}

String url = graphHost + "/v1.0/users?$filter=" +
        encode("onPremisesSamAccountName eq '" + literal(lanId) + "'") +
        "&$select=" + selectedProperties + "&$top=" + limit + "&$count=true";
```

`nextLink` validation before following:

```java
URI next = URI.create(page.get("@odata.nextLink").asText());
if (!"https".equalsIgnoreCase(next.getScheme())
        || !expectedHost.equalsIgnoreCase(next.getHost())
        || !"/v1.0/users".equals(next.getPath())) {
    throw new IllegalStateException("Unexpected Graph page URL");
}
```

Token and headers:

```java
AccessToken token = credential.getTokenSync(
        new TokenRequestContext().addScopes(graphScope));
// cache until shortly before token.getExpiresAt()

headers.set("Authorization", "Bearer " + token.getToken());
headers.set("ConsistencyLevel", "eventual");
headers.set("Accept", "application/json");
```

## Security rules

- Log only HTTP status and the Graph `request-id`; tokens and response bodies (personal data) stay out of logs.
- Validate every `nextLink` scheme, host, and path before following it.
- Use the single explicit production credential from the table;
  developer credential chains belong only to local tooling.
- Disable redirects on the Graph client.
- Build filter values through the literal-escaping and encoding snippet only.
- Bound retries to 429/503, honor `Retry-After`, and cap total delay;
  the final failure goes through the existing failure path, never an empty result.
