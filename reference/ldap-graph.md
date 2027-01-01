# LDAP to Microsoft Graph implementation reference

Implementation material for the `ldap_to_graph` task.
For choosing a disposition per attribute
(token claim, directory lookup, not needed), use [ldap-entra-reference.md](ldap-entra-reference.md).

## Delegated access only

The organization allows only delegated access to Microsoft Graph, for every application.
The API calls Graph on behalf of the signed-in user, with the OAuth 2.0
[on-behalf-of flow](https://learn.microsoft.com/en-us/entra/identity-platform/v2-oauth2-on-behalf-of-flow):

1. The caller sends the user's access token, issued for the API.
2. The API's app registration exchanges that token for a Graph token,
   and authenticates the exchange with the workload identity.
3. The API calls Graph with the new token, as that user.

Application permissions and app-only tokens are not used.
A lookup with no signed-in user, such as in a batch job, is a **conflict**.

## Property mapping

Graph `/users` queries tenant users, not an LDAP base DN.
Each row with a parity caution is a potential **conflict** with the current behavior.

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
| `memberOf` | none (unsupported) | A directory lookup is unsupported. Use the `groups` token claim or app roles. |

LDAP attribute names are case-insensitive; existing mapper code may read them case-sensitively.
Compare actual returned keys when establishing current behavior.

## Permissions

| Selected properties | Least-privilege delegated permission |
| --- | --- |
| `id`, `displayName`, `givenName`, `surname`, `mail`, `userPrincipalName` only | `User.ReadBasic.All` |
| Any other property (`department`, `mailNickname`, phones, `onPremises*`) | `User.Read.All` |

`Directory.Read.All` and any write permission exceed lookup needs.
The permissions are granted to the API's app registration, not to the workload identity,
and an administrator consents to them.
The signed-in user's own access to the directory also limits what a call returns.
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

The API's app registration makes the exchange, and the workload identity is its credential.
No client secret or certificate is needed.
Add a federated identity credential to the app registration:

| Host | What the app registration trusts | Client assertion |
| --- | --- | --- |
| AKS / CAKS with Workload Identity | The service account, annotated with the app registration's client ID | The token in `AZURE_FEDERATED_TOKEN_FILE` |
| Azure Container Apps | A [user-assigned managed identity](https://learn.microsoft.com/en-us/entra/workload-id/workload-identity-federation-config-app-trust-managed-identity) | That identity's token for `api://AzureADTokenExchange/.default` |

A system-assigned managed identity can't be a federated credential of an app registration: it is a **blocker**.
For sovereign clouds, the authority, Graph host, scope, and token exchange audience come from settings,
not the public-cloud constants.
Use the pod's workload identity, never the cluster or kubelet identity.
See
[OnBehalfOfCredential for Java](https://learn.microsoft.com/en-us/java/api/com.azure.identity.onbehalfofcredentialbuilder)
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
// AKS / CAKS. clientId and tenantId are the app registration's.
// On Azure Container Apps they come from the app_client_id and tenant_id settings,
// and the assertion is the managed identity's token instead.
TokenCredential credential = new OnBehalfOfCredentialBuilder()
        .tenantId(tenantId)
        .clientId(clientId)
        .authorityHost(authority)
        .clientAssertion(() -> readString(federatedTokenFile)) // read each time: the file rotates
        .userAssertion(incomingAccessToken) // the signed-in user's token for the API
        .build();

AccessToken token = credential.getTokenSync(
        new TokenRequestContext().addScopes(graphScope)); // https://graph.microsoft.com/.default

headers.set("Authorization", "Bearer " + token.getToken());
headers.set("ConsistencyLevel", "eventual");
headers.set("Accept", "application/json");
```

## Security rules

- Log only HTTP status and the Graph `request-id`; tokens and response bodies (personal data) stay out of logs.
- Validate every `nextLink` scheme, host, and path before following it.
- Use only the explicit production credential above; developer credential chains belong only to local tooling.
- A credential and its Graph token belong to one user: never share or cache them across users.
- Disable redirects on the Graph client.
- Build filter values through the literal-escaping and encoding snippet only.
- Bound retries to 429/503, honor `Retry-After`, and cap total delay;
  the final failure goes through the existing failure path, never an empty result.
