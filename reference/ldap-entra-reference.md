title: Access token claims reference - Microsoft identity platform | Microsoft Learn

# LDAP lookup migration reference for Microsoft Entra ID

Use this reference to inventory LDAP lookups and decide whether each value should come from an access-token claim,
an approved Entra-backed directory lookup, or nowhere in the target design.
It summarizes the Microsoft Entra access-token, ID-token, optional-claims,
and claims-customization references listed at the end.

## Migration principles

- Start from what the application actually consumes, not just the LDAP attributes requested by a query.
  Record the lookup purpose, filter, search scope, caller, and every consumer.
- Use Entra `oid` as the stable user object identifier within a tenant.
  Include `tid` where tenant context is needed.
  `sub` is stable but pairwise to an application; usernames, email addresses,
  and display names are mutable and are not authorization keys.
- Use access tokens to authorize API calls.
  An ID token is for the client that signed in the user;
  an API must not accept an ID token in place of its access token.
- A claim is available only when the token configuration and flow provide it.
  Do not assume a claim is always present or appears in a particular order.
  Check actual tokens issued for the target application and environment.
- Claims added to an access token are configured on the API/resource application that receives the token,
  not on the client requesting it.
  Confirm the token version and token type as well as the receiving API's configuration.
- Prefer app roles for application entitlements and delegated scopes for delegated API access.
  Do not equate an LDAP attribute or group name with an authorization decision without documenting
  and testing the existing policy.
- Use Microsoft Graph or another approved Entra-backed lookup only
  when a required value is not adequately available in claims.
  Confirm the API, permission model, consent, calling identity, data minimization,
  and runtime behavior with the Entra and application owners.
- Treat claims customization as configuration, not a way to redefine restricted claims.
  Claims mapping policies supersede other claims customization for the affected application;
  agree which mechanism owns the configuration.

## Lookup-to-target mapping

| LDAP value or pattern | Common purpose | Entra target to assess | Migration cautions |
| --- | --- | --- | --- |
| `objectGUID` or another directory object key | Correlate a directory record | Entra `oid`, with `tid` for tenant context | Do not assume the old directory identifier equals `oid`; plan an explicit identity crosswalk if records must be linked. The same person has a different `oid` in a different tenant. |
| `sAMAccountName` | Login hint, LAN ID search, or legacy account key | `onpremisesSamAccountName` may be available as a directory property or configured claim source; otherwise an approved lookup | Not a durable identity key, and not a default token claim in the references. Preserve a LAN-ID search only if the product needs it; use `oid` for persisted identity and authorization joins. |
| `cn`, `displayName` | Human-readable display | `name` or a directory lookup | Display values can change and are not unique. Do not use for authorization or record identity. |
| `givenName`, `sn` | First and family names | `given_name`, `family_name`, or a directory lookup | Optional claims may require the `profile` scope. Confirm availability in the token type the application actually uses. |
| `mail`, `userPrincipalName` | Contact address or sign-in hint | `email`, `preferred_username`, or `upn` only for display/hints; otherwise a directory lookup or direct user-provided value | These values can be absent, mutable, or not addressable. Never use them as authorization keys or durable user identifiers. `preferred_username` is present only in v2 tokens when requested as documented. |
| `telephoneNumber`, `mobile` | Contact or notification details | No general default claim in the supplied references; use an approved directory lookup only if required | Confirm whether the feature needs the data, whether it is populated, and the approved access permissions. Avoid copying unnecessary personal data into tokens. |
| `department` | Profile display, routing, or business rule | Approved custom claim from the user attribute, if supported and configured; otherwise an approved directory lookup | Not a default claim in the supplied references. If used in a business rule, identify the rule owner and test its behavior; do not silently substitute display text for an entitlement. |
| `mailNickname` | Legacy alias or external authorization-system key | Approved custom claim or directory lookup if the target still requires the alias; otherwise replace the dependency | Not a stable identity key. If it is used as an OES/FGA subject identifier, map the authorization model deliberately rather than assuming an Entra app role has the same semantics. |
| `memberOf` | Group-based access or group display | Prefer Entra app roles for application entitlements. If direct group membership is still required, configure and validate the `groups` claim or use an approved Graph lookup | Group claims require application configuration and can be omitted for overage. Handle overage using Microsoft Graph; do not rely on legacy Azure AD Graph URLs in token data. Group membership is not automatically equivalent to OES policy. |
| LDAP bind account and search | Read directory records on behalf of the application | Workload identity plus an approved Entra-backed API and least-privilege permissions | A managed identity or app registration is a caller identity, not a drop-in LDAP bind. Confirm delegated versus application permissions, admin consent, data access, throttling, paging, caching, and failure behavior. |

The table gives candidates, not a promise that a claim will be emitted.
Validate the selected source and claim name with the Entra application owner.
Claims customization supports configured user attributes and transformations,
but restricted claim names cannot be used as custom claim types.

## Inventory and decision workflow

1. Find every LDAP search and record the base DN, filter, scope, requested attributes, bind identity,
   and configuration source.
   Trace each returned field to its mapper, API response, UI, authorization check, persistence, and downstream caller.
2. Record the behavior for each lookup: who can call it, how the search key is supplied,
   what happens for the current user versus a supplied user ID, what fields are returned,
   and whether an authorization decision is made.
3. Classify each attribute as `token-claim`, `approved-directory-lookup`, or `not-needed`.
   An attribute with no decision yet is unresolved: leave its disposition absent.
   Do not add a `tbd` value, because the [`ldap_attributes` decision](decisions.yaml) has only these three dispositions.
   For a directory lookup, name the approved mechanism and record its permissions and calling identity.
4. Configure and validate API access-token handling separately: issuer, environment-specific audience, tenant,
   allowed calling applications, token type, and required roles or scopes.
   Do not infer this contract from an ID token or from source configuration alone.
5. Test the target behavior against the legacy behavior in non-production, including allowed and denied calls,
   missing attributes, duplicate or unknown search results, group overage, and lookup/API failures.
   Remove the LDAP path only after the required replacement behavior is in place and validated.

For user-supplied values used in LDAP filters, inspect escaping and validation.
When moving to Graph, use typed API parameters and encode values according to the API contract;
do not carry unsafe string concatenation into a replacement search.

## MMD example

The MMD API findings illustrate why requested attributes and required attributes must be separated.
The source binds to LDAP and searches by `sAMAccountName`; it requests `cn`, `sn`, `givenname`, `mail`, phone/mobile,
`memberOf`, `mailNickname`, and `department`.

| Observed MMD field or behavior | Finding | Mapping decision to validate |
| --- | --- | --- |
| `sAMAccountName` / supplied `lanId` | Used to find a profile. A blank `lanId` selects the logged-in user; a supplied ID follows a separate profile path. | Decide whether users still need supplied-LAN-ID lookup. Keep the durable application identity on `oid`; confirm the allowed caller and authorization policy for looking up another person's profile. |
| Name and contact fields | The profile mapper consumes name/contact values. | Use suitable name claims for display when available; confirm which contact fields are actually required. Use an approved directory lookup only for required fields absent from the token. |
| `department` | Consumed by the profile mapper and used in loan validation. | Confirm the business owner and exact validation semantics. A department claim or Graph value is not an entitlement by itself. |
| `mailNickname` | Consumed as the OES user identifier. | Resolve the OES-to-Entra authorization mapping. Do not treat this alias as the user's durable key; prefer app roles or an approved alternative for target authorization. |
| `memberOf` | Requested by LDAP but not consumed by the inspected mapper. | Mark not needed unless another consumer or effective policy is found. Do not add a Graph group lookup solely because LDAP requests it. |
| Name search | Returns directory results; no visible entitlement check was found in the inspected source. | Confirm the intended access boundary and search restrictions with API/security owners before preserving the behavior. |

These are source observations, not proof of deployed LDAP policy, effective bind permissions,
or production authorization.
New lookup-contract evidence belongs in each TLA's `evidence/capability-directory-lookup.md`;
the [MMD identity and authorization findings](discovery-data/mmd/identity-authorization-findings.md) are an existing
example, not the new report contract.

## Token and claim checks

- Validate JWT signature, issuer, audience, and time validity with the API's supported security framework.
  Apply tenant and calling-application restrictions at the approved enforcement point.
  Do not authorize from a decoded but unvalidated token.
- `roles` represents assigned app roles and can represent application permissions in app-only tokens.
  `scp` represents delegated scopes in user tokens.
  Validate expected values against the API's configured permissions.
- `groups` is optional and can be omitted when membership exceeds token-size limits.
  If an overage marker is present, follow an approved Microsoft Graph retrieval design.
  Avoid depending on the token-provided legacy endpoint URL.
- `idtyp` can identify app-only access tokens when configured as documented.
  Do not infer a human user from the presence of a token alone.
- Do not use opaque/internal claims such as `aio` or `rh` as application data.
  Do not hard-depend on optional claims being present.

## Source references

- [Access token claims reference](https://learn.microsoft.com/en-us/entra/identity-platform/access-token-claims-reference)
- [ID token claims reference](https://learn.microsoft.com/en-us/entra/identity-platform/id-token-claims-reference)
- [Optional claims reference](https://learn.microsoft.com/en-us/entra/identity-platform/optional-claims-reference)
- [Claims customization](https://learn.microsoft.com/en-us/entra/identity-platform/reference-claims-customization)
- [Repository identity and authorization target guidance](docs/agents/replatform-target-state-reference.md#identity-and-authorization)
- [Repository identity schema](.agents/skills/replatform-discovery/data-model.md#identity-and-authorization-contract)

---

## Access token claims reference - Microsoft identity platform | Microsoft Learn

Access tokens are [JSON web tokens (JWT)](https://wikipedia.org/wiki/JSON_Web_Token).
JWTs contain the following pieces:

- **Header** - Provides information about how to validate the token including information about the type of token
  and its signing method.
- **Payload** - Contains all of the important data about the user or application that's attempting to call the service.
- **Signature** - Is the raw material used to validate the token.

Each piece is separated by a period (`.`) and separately Base 64 encoded.

Claims are present only if a value exists to fill it.
An application shouldn't take a dependency on a claim being present.
Examples include `pwd_exp` (not every tenant requires passwords to expire) and `family_name`
([client credential](v2-oauth2-client-creds-grant-flow) flows are on behalf of applications that don't have names).
The access token will always contain sufficient claims for access evaluation.

The Microsoft identity platform uses some claims to help secure tokens for reuse.
The description of `Opaque` marks these claims as not being for public consumption.
These claims may or may not appear in a token, and new ones may be added without notice.

Important

Applications should not take hard dependency on claims being present or in specific order.
New claims can be added or a claim can be changed from optional to required as new features are supported.

### Header claims

| Claim | Format | Description |
| --- | --- | --- |
| `typ` | String - always `JWT` | Indicates that the token is a JWT. |
| `alg` | String | Indicates the algorithm used to sign the token, for example, `RS256`. |
| `kid` | String | Specifies the thumbprint for the public key used for validating the signature of the token. Emitted in both v1.0 and v2.0 access tokens. |
| `x5t` | String | Functions the same (in use and value) as `kid`. `x5t` and is a legacy claim emitted only in v1.0 access tokens for compatibility purposes. |

### Payload claims

| Claim | Format | Description | Authorization considerations |
| --- | --- | --- | --- |
| `acrs` | JSON array of strings | Indicates the Auth Context IDs of the operations that the bearer is eligible to perform. Auth Context IDs can be used to trigger a demand for step-up authentication from within your application and services. Often used along with the `xms_cc` claim. |  |
| `aud` | String, an Application ID URI or GUID | Identifies the intended audience of the token. In v2.0 tokens, this value is always the client ID of the API. In v1.0 tokens, it can be the client ID or the resource URI used in the request. The value can depend on how the client requested the token. | This value must be validated, reject the token if the value doesn't match the intended audience. |
| `iss` | String, a security token service (STS) URI | Identifies the STS that constructs and returns the token, and the Microsoft Entra tenant of the authenticated user. If the token issued is a v2.0 token (see the `ver` claim), the URI ends in `/v2.0`. The GUID that indicates that the user is a consumer user from a Microsoft account is `9188040d-6c67-4c5b-b112-36a304b66dad`. | The application can use the GUID portion of the claim to restrict the set of tenants that can sign in to the application, if applicable. |
| `idp` | String, usually an STS URI | Records the identity provider that authenticated the subject of the token. This value is identical to the value of the Issuer claim unless the user account isn't in the same tenant as the issuer, such as guests. Use the value of `iss` if the claim isn't present. For personal accounts being used in an organizational context (for instance, a personal account invited to a Microsoft Entra tenant), the `idp` claim may be 'live.com' or an STS URI containing the Microsoft account tenant `9188040d-6c67-4c5b-b112-36a304b66dad`. This claim is emitted in federated domain scenarios involving guests users and should always be sent in managed domain scenarios. |  |
| `iat` | int, a Unix timestamp | Specifies when the authentication for this token occurred. |  |
| `nbf` | int, a Unix timestamp | Specifies the time after which the JWT can be processed. |  |
| `exp` | int, a Unix timestamp | Specifies the expiration time before which the JWT can be accepted for processing. A resource may reject the token before this time as well. The rejection can occur for a required change in authentication or when a token is revoked. |  |
| `aio` | Opaque String | An internal claim used by Microsoft Entra ID to record data for token reuse. Resources shouldn't use this claim. |  |
| `acr` | String, a `0` or `1`, only present in v1.0 tokens | A value of `0` for the "Authentication context class" claim indicates the end-user authentication didn't meet the requirements of ISO/IEC 29115. |  |
| `amr` | JSON array of strings | Identifies the authentication method of the subject of the token. |  |
| `appid` | String, a GUID, only present in v1.0 tokens | The application ID of the client using the token. The application can act as itself or on behalf of a user. The application ID typically represents an application object, but it can also represent a service principal object in Microsoft Entra ID. | `appid` may be used in authorization decisions. |
| `azp` | String, a GUID, only present in v2.0 tokens | A replacement for `appid`. The application ID of the client using the token. The application can act as itself or on behalf of a user. The application ID typically represents an application object, but it can also represent a service principal object in Microsoft Entra ID. | `azp` may be used in authorization decisions. |
| `appidacr` | String, a `0`, `1`, or `2`, only present in v1.0 tokens | Indicates authentication method of the client. For a public client, the value is `0`. When you use the client ID and client secret, the value is `1`. When you use a client certificate for authentication, the value is `2`. |  |
| `azpacr` | String, a `0`, `1`, or `2`, only present in v2.0 tokens | A replacement for `appidacr`. Indicates the authentication method of the client. For a public client, the value is `0`. When you use the client ID and client secret, the value is `1`. When you use a client certificate for authentication, the value is `2`. |  |
| `preferred_username` | String, only present in v2.0 tokens. | The primary username that represents the user. The value could be an email address, phone number, or a generic username without a specified format. Use the value for username hints and in human-readable UI as a username. To receive this claim, use the `profile` scope. | Since this value is mutable, don't use it to make authorization decisions. |
| `name` | String | Provides a human-readable value that identifies the subject of the token. The value can vary, it's mutable, and is for display purposes only. To receive this claim, use the `profile` scope. | Don't use this value to make authorization decisions. |
| `scp` | String, a space separated list of scopes | The set of scopes exposed by the application for which the client application has requested (and received) consent. Only included for user tokens. Can include preauthorized scopes, which might not be grantable in all tenants. | The application should verify that these scopes are valid ones exposed by the application, and make authorization decisions based on the value of these scopes. |
| `roles` | Array of strings, a list of permissions | The set of permissions exposed by the application that the requesting application or user has been given permission to call. The [client credential flow](v2-oauth2-client-creds-grant-flow) uses this set of permission in place of user scopes for application tokens. For user tokens, this set of values contains the assigned roles of the user on the target application. Can include preauthorized app roles, which might not be grantable in all tenants. | These values can be used for managing access, such as enforcing authorization to access a resource. |
| `wids` | Array of [RoleTemplateID](../identity/role-based-access-control/permissions-reference#all-roles) GUIDs | Denotes the tenant-wide roles assigned to this user, from the section of roles present in [Microsoft Entra built-in roles](../identity/role-based-access-control/permissions-reference#all-roles). The `groupMembershipClaims` property of the [application manifest](reference-app-manifest) configures this claim on a per-application basis. Set the claim to `All` or `DirectoryRole`. | These values can be used for managing access, such as enforcing authorization to access a resource. |
| `groups` | JSON array of GUIDs | Provides object IDs that represent the group memberships of the subject. The `groupMembershipClaims` property of the [application manifest](reference-app-manifest) configures the groups claim on a per-application basis. A value of `null` excludes all groups, a value of `SecurityGroup` includes directory roles and Active Directory Security Group memberships, and a value of `All` includes both Security Groups and Microsoft 365 Distribution Lists. For other flows, if the number of groups the user is in goes over 150 for SAML and 200 for JWT, then Microsoft Entra ID adds an overage claim to the claim sources. The claim sources point to the Microsoft Graph endpoint that contains the list of groups for the user. | These values can be used for managing access, such as enforcing authorization to access a resource. |
| `hasgroups` | Boolean | If present, always `true`, indicates whether the user is in at least one group. Indicates that the client should use the Microsoft Graph API to determine the groups (`https://graph.microsoft.com/v1.0/users/{userID}/getMemberObjects`) of the user. |  |
| `groups:src1` | JSON object | Includes a link to the full groups list for the user when token requests are too large for the token. For JWTs as a distributed claim, for SAML as a new claim in place of the `groups` claim. **Example JWT Value**: `"groups":"src1"``"_claim_sources`: `"src1" : { "endpoint" : "https://graph.microsoft.com/v1.0/users/{userID}/getMemberObjects" }` |  |
| `sub` | String | The principal associated with the token. For example, the user of an application. This value is immutable, don't reassign or reuse. The subject is a pairwise identifier that's unique to a particular application ID. If a single user signs into two different applications using two different client IDs, those applications receive two different values for the subject claim. Using the two different values depends on architecture and privacy requirements. See also the `oid` claim, which does remain the same across applications within a tenant. | This value can be used to perform authorization checks, such as when the token is used to access a resource, and can be used as a key in database tables. |
| `oid` | String, a GUID | The immutable identifier for the requestor, which is the verified identity of the user or service principal. This ID uniquely identifies the requestor across applications. Two different applications signing in the same user receive the same value in the `oid` claim. The `oid` can be used when making queries to Microsoft online services, such as the Microsoft Graph. The Microsoft Graph returns this ID as the `id` property for a given user account. Because the `oid` allows multiple applications to correlate principals, to receive this claim for users use the `profile` scope. If a single user exists in multiple tenants, the user contains a different object ID in each tenant. Even though the user logs into each account with the same credentials, the accounts are different. | This value can be used to perform authorization checks, such as when the token is used to access a resource, and can be used as a key in database tables. |
| `tid` | String, a GUID | Represents the tenant that the user is signing in to. For work and school accounts, the GUID is the immutable tenant ID of the organization that the user is signing in to. For sign-ins to the personal Microsoft account tenant (services like Xbox, Teams for Life, or Outlook), the value is `9188040d-6c67-4c5b-b112-36a304b66dad`. To receive this claim, the application must request the `profile` scope. | This value should be considered in combination with other claims in authorization decisions. |
| `sid` | String, a GUID | Represents an unique identifier for a session and will be generated when a new session is established. |  |
| `unique_name` | String, only present in v1.0 tokens | Provides a human readable value that identifies the subject of the token. | This value can be different within a tenant and use it only for display purposes. |
| `uti` | String | Token identifier claim, equivalent to `jti` in the JWT specification. Unique, per-token identifier that is case-sensitive. |  |
| `rh` | Opaque String | An internal claim used by Azure to revalidate tokens. Resources shouldn't use this claim. |  |
| `ver` | String, either `1.0` or `2.0` | Indicates the version of the access token. |  |
| `xms_cc` | JSON array of strings | Indicates whether the client application that acquired the token is capable of handling claims challenges. It's often used along with claim `acrs`. This claim is commonly used in Conditional Access and Continuous Access Evaluation scenarios. The resource server or service application that the token is issued for controls the presence of this claim in a token. A value of `cp1` in the access token is the authoritative way to identify that a client application is capable of handling a claims challenge. For more information, see [Claims challenges, claims requests and client capabilities](claims-challenge?tabs=dotnet). |  |

Note

The `roles`, `groups`, `scp`, and `wids` claims are not an exhaustive list of how a resource might authorize a user
or application, nor are they an exhaustive list of permissions granted to the caller.
The target resource may use another method to authorize access to its protected resources.

#### Groups overage claim

Microsoft Entra ID limits the number of object IDs
that it includes in the groups claim to stay within the size limit of the HTTP header.
If a user is a member of more groups than the overage limit
(150 for SAML tokens, 200 for JWT tokens), then Microsoft Entra ID doesn't emit the groups claim in the token.
Instead, it includes an overage claim in the token
that indicates to the application to query the Microsoft Graph API to retrieve the group membership of the user.

```JSON
{
    ...
    "_claim_names": {
        "groups": "src1"
    },
    "_claim_sources": {
        "src1": {
            "endpoint": "[Url to get this user's group membership from]"
        }   
    }
    ...
}
```

Use the `BulkCreateGroups.ps1` provided in the
[App Creation Scripts](https://github.com/Azure-Samples/active-directory-aspnetcore-webapp-openidconnect-v2/tree/master/5-WebApp-AuthZ/5-2-Groups/AppCreationScripts)
folder to help test overage scenarios.

Note

The URL returned will be an Azure AD Graph URL (that is, graph.windows.net).
Instead of relying on this URL, services should instead use the `idtyp` optional claim
(which identifies whether the token is an app or app+user token)
to construct a Microsoft Graph URL for querying the full list of groups.

#### v1.0 basic claims

The v1.0 tokens include the following claims if applicable, but not v2.0 tokens by default.
To use these claims for v2.0, the application requests them using [optional claims](optional-claims).

| Claim | Format | Description |
| --- | --- | --- |
| `ipaddr` | String | The IP address the user authenticated from. |
| `onprem_sid` | String, in [SID format](/en-us/windows/win32/secauthz/sid-components) | In cases where the user has an on-premises authentication, this claim provides their SID. Use this claim for authorization in legacy applications. |
| `pwd_exp` | int, a Unix timestamp | Indicates when the user's password expires. |
| `pwd_url` | String | A URL where users can reset their password. |
| `in_corp` | boolean | Signals if the client is signing in from the corporate network. |
| `nickname` | String | Another name for the user, separate from first or last name. |
| `family_name` | String | Provides the last name, surname, or family name of the user as defined on the user object. |
| `given_name` | String | Provides the first or given name of the user, as set on the user object. |
| `upn` | String | The username of the user. May be a phone number, email address, or unformatted string. Only use for display purposes and providing username hints in reauthentication scenarios. |

#### amr claim

Identities can authenticate in different ways, which may be relevant to the application.
The `amr` claim is an array that can contain multiple items, such as `["mfa", "rsa", "pwd"]`,
for an authentication that used both a password and the Authenticator app.

| Value | Description |
| --- | --- |
| `pwd` | Password authentication, either a user's Microsoft password or a client secret of an application. |
| `rsa` | Authentication was based on the proof of an RSA key, for example with the [Microsoft Authenticator app](https://aka.ms/AA2kvvu). This value also indicates the use of a self-signed JWT with a service owned X509 certificate in authentication. |
| `otp` | One-time passcode using an email or a text message. |
| `fed` | Indicates the use of a federated authentication assertion (such as JWT or SAML). |
| `wia` | Windows Integrated Authentication |
| `mfa` | Indicates the use of [Multifactor authentication](../identity/authentication/concept-mfa-howitworks). Includes the other authentication methods when this claim is present. |
| `ngcmfa` | Equivalent to `mfa`, used for provisioning of certain advanced credential types. |
| `wiaormfa` | The user used Windows or an MFA credential to authenticate. |
| `none` | Indicates no completed authentication. |

---

### title: Claims customization - Microsoft identity platform | Microsoft Learn canonicalUrl: https://learn.microsoft.com/en-us/entra/identity-platform/reference-claims-customization

## Claims customization - Microsoft identity platform | Microsoft Learn

A policy object represents a set of rules enforced on individual applications or on all applications in an organization.
Each type of policy has a unique structure,
with a set of properties that are then applied to objects to which they're assigned.

Microsoft Entra ID supports two ways to customize claims using Microsoft Graph/PowerShell for your applications:

- Using [Custom Claims Policy (Preview)](claims-customization-custom-claims-policy)
- Using [Claims Mapping Policy](claims-customization-powershell)

Custom claims policy and claims mapping policy are two different types of policy objects
that modify the claims included in tokens.

[Custom Claims Policy(Preview)](/en-us/graph/api/resources/customclaimspolicy) allows admins to customize additional
claims for their applications.
It can be used interchangeably with the [claims customization](saml-claims-customization) offered through the Microsoft
Entra admin center allowing admins to manage claims either through the Microsoft Entra admin center or MS
Graph/PowerShell.
Both Custom Claims Policy and [claims customization](saml-claims-customization) offered through Microsoft Entra admin
center use the same underlying policy to configure additional claims for the service principals.
However, admins can only configure one [Custom Claims Policy(Preview)](/en-us/graph/api/resources/customclaimspolicy)
per service principal.
The `PUT` method allows admins to create
or replace an existing a policy object with the values passed in the request body
while `PATCH` method allows admins to update the policy object with the values which are passed in the request body.
Learn [how to configure and manage](claims-customization-custom-claims-policy) additional claims using Custom Claims
Policy here.

[Claims Mapping Policy](/en-us/graph/api/resources/claimsmappingpolicy) also allows admins to customize additional
claims for their applications.
Admins can configure one Claims Mapping Policy and assign it to multiple applications in their tenant.
If an admin chooses to use Claims Mapping Policy to manage additional claims for their applications,
they won't be able to edit or update the claims in the [claims customization](saml-claims-customization) blade in
Microsoft Entra admin center for those applications.
Learn [how to configure and manage](claims-customization-powershell) additional claims using Claims Mapping Policy here.

Note

Claims Mapping Policy supersedes both Custom Claims policy
and the [claims customization](saml-claims-customization) offered through the Microsoft Entra admin center.
Customizing claims for an application using the Claims Mapping Policy means that tokens issued for
that application will ignore the configuration in Custom Claims Policy
or the configuration in [claims customization](saml-claims-customization) blade on Microsoft Entra admin center.
For more information on claims customization,
see [Customize claims issued in the token for enterprise applications](saml-claims-customization).

### Claim sets

The following table lists the sets of claims that define how and when they're used in tokens.

| Claim set | Description |
| --- | --- |
| Core claim set | Present in every token regardless of the policy. These claims are also considered restricted, and can't be modified. |
| Basic claim set | Includes the claims that are included by default for tokens in addition to the core claim set. You can omit or modify basic claims by using the custom claims policies and claims mapping policies. |
| Restricted claim set | Can't be modified using a policy. The data source can't be changed, and no transformation is applied when generating these claims. |

#### JSON Web Token (JWT) restricted claim set

The following claims are in the restricted claim set for a JWT.

- `.`
- `_claim_names`
- `_claim_sources`
- `aai`
- `access_token`
- `account_type`
- `acct`
- `acr`
- `acrs`
- `actor`
- `actortoken`
- `ageGroup`
- `aio`
- `altsecid`
- `amr`
- `app_chain`
- `app_displayname`
- `app_res`
- `appctx`
- `appctxsender`
- `appid`
- `appidacr`
- `assertion`
- `at_hash`
- `aud`
- `auth_data`
- `auth_time`
- `authorization_code`
- `azp`
- `azpacr`
- `bk_claim`
- `bk_enclave`
- `bk_pub`
- `brk_client_id`
- `brk_redirect_uri`
- `c_hash`
- `ca_enf`
- `ca_policy_result`
- `capolids`
- `capolids_latebind`
- `cc`
- `cert_token_use`
- `child_client_id`
- `child_redirect_uri`
- `client_id`
- `client_ip`
- `cloud_graph_host_name`
- `cloud_instance_host_name`
- `cloud_instance_name`
- `CloudAssignedMdmId`
- `cnf`
- `code`
- `controls`
- `controls_auds`
- `credential_keys`
- `csr`
- `csr_type`
- `ctry`
- `deviceid`
- `dns_names`
- `domain_dns_name`
- `domain_netbios_name`
- `e_exp`
- `email`
- `endpoint`
- `enfpolids`
- `exp`
- `expires_on`
- `extn. as prefix`
- `fido_auth_data`
- `fido_ver`
- `fwd`
- `fwd_appidacr`
- `grant_type`
- `graph`
- `group_sids`
- `groups`
- `hasgroups`
- `hash_alg`
- `haswids`
- `home_oid`
- `home_puid`
- `home_tid`
- `iat`
- `identityprovider`
- `idp`
- `idtyp`
- `in_corp`
- `instance`
- `inviteTicket`
- `ipaddr`
- `isbrowserhostedapp`
- `iss`
- `isViral`
- `jwk`
- `key_id`
- `key_type`
- `login_hint`
- `mam_compliance_url`
- `mam_enrollment_url`
- `mam_terms_of_use_url`
- `mdm_compliance_url`
- `mdm_enrollment_url`
- `mdm_terms_of_use_url`
- `msgraph_host`
- `msproxy`
- `nameid`
- `nbf`
- `netbios_name`
- `nickname`
- `nonce`
- `oid`
- `on_prem_id`
- `onprem_sam_account_name`
- `onprem_sid`
- `openid2_id`
- `origin_header`
- `password`
- `platf`
- `polids`
- `pop_jwk`
- `preferred_username`
- `previous_refresh_token`
- `primary_sid`
- `prov_data`
- `puid`
- `pwd_exp`
- `pwd_url`
- `rdp_bt`
- `redirect_uri`
- `refresh_token`
- `refresh_token_issued_on`
- `refreshtoken`
- `request_nonce`
- `resource`
- `rh`
- `role`
- `roles`
- `rp_id`
- `rt_type`
- `scope`
- `scp`
- `secaud`
- `sid`
- `sid`
- `signature`
- `signin_state`
- `source_anchor`
- `src1`
- `src2`
- `sub`
- `target_deviceid`
- `tbid`
- `tbidv2`
- `tenant_ctry`
- `tenant_display_name`
- `tenant_id`
- `tenant_region_scope`
- `tenant_region_sub_scope`
- `thumbnail_photo`
- `tid`
- `tokenAutologonEnabled`
- `trustedfordelegation`
- `ttr`
- `unique_name`
- `upn`
- `user_agent`
- `user_setting_sync_url`
- `username`
- `uti`
- `ver`
- `verified_primary_email`
- `verified_secondary_email`
- `vnet`
- `vsm_binding_key`
- `wamcompat_client_info`
- `wamcompat_id_token`
- `wamcompat_scopes`
- `wids`
- `win_ver`
- `x5c_ca`
- `xcb2b_rclient`
- `xcb2b_rcloud`
- `xcb2b_rtenant`
- `ztdid`

Note

Any claim starting with `xms_` is restricted.

#### SAML restricted claim set

The following table lists the SAML claims that are in the restricted claim set.

Restricted Claim type (URI):

- `http://schemas.microsoft.com/2012/01/devicecontext/claims/ismanaged`
- `http://schemas.microsoft.com/2014/02/devicecontext/claims/isknown`
- `http://schemas.microsoft.com/2014/03/psso`
- `http://schemas.microsoft.com/2014/09/devicecontext/claims/iscompliant`
- `http://schemas.microsoft.com/claims/authnmethodsreferences`
- `http://schemas.microsoft.com/claims/groups.link`
- `http://schemas.microsoft.com/identity/claims/accesstoken`
- `http://schemas.microsoft.com/identity/claims/acct`
- `http://schemas.microsoft.com/identity/claims/agegroup`
- `http://schemas.microsoft.com/identity/claims/aio`
- `http://schemas.microsoft.com/identity/claims/identityprovider`
- `http://schemas.microsoft.com/identity/claims/objectidentifier`
- `http://schemas.microsoft.com/identity/claims/openid2_id`
- `http://schemas.microsoft.com/identity/claims/puid`
- `http://schemas.microsoft.com/identity/claims/scope`
- `http://schemas.microsoft.com/identity/claims/tenantid`
- `http://schemas.microsoft.com/identity/claims/xms_et`
- `http://schemas.microsoft.com/ws/2008/06/identity/claims/authenticationinstant`
- `http://schemas.microsoft.com/ws/2008/06/identity/claims/authenticationmethod`
- `http://schemas.microsoft.com/ws/2008/06/identity/claims/confirmationkey`
- `http://schemas.microsoft.com/ws/2008/06/identity/claims/denyonlyprimarygroupsid`
- `http://schemas.microsoft.com/ws/2008/06/identity/claims/denyonlyprimarysid`
- `http://schemas.microsoft.com/ws/2008/06/identity/claims/denyonlywindowsdevicegroup`
- `http://schemas.microsoft.com/ws/2008/06/identity/claims/expiration`
- `http://schemas.microsoft.com/ws/2008/06/identity/claims/expired`
- `http://schemas.microsoft.com/ws/2008/06/identity/claims/groups`
- `http://schemas.microsoft.com/ws/2008/06/identity/claims/groupsid`
- `http://schemas.microsoft.com/ws/2008/06/identity/claims/ispersistent`
- `http://schemas.microsoft.com/ws/2008/06/identity/claims/role`
- `http://schemas.microsoft.com/ws/2008/06/identity/claims/role`
- `http://schemas.microsoft.com/ws/2008/06/identity/claims/samlissuername`
- `http://schemas.microsoft.com/ws/2008/06/identity/claims/wids`
- `http://schemas.microsoft.com/ws/2008/06/identity/claims/windowsdeviceclaim`
- `http://schemas.microsoft.com/ws/2008/06/identity/claims/windowsdevicegroup`
- `http://schemas.microsoft.com/ws/2008/06/identity/claims/windowsfqbnversion`
- `http://schemas.microsoft.com/ws/2008/06/identity/claims/windowssubauthority`
- `http://schemas.microsoft.com/ws/2008/06/identity/claims/windowsuserclaim`
- `http://schemas.xmlsoap.org/ws/2005/05/identity/claims/authentication`
- `http://schemas.xmlsoap.org/ws/2005/05/identity/claims/authorizationdecision`
- `http://schemas.xmlsoap.org/ws/2005/05/identity/claims/denyonlysid`
- `http://schemas.xmlsoap.org/ws/2005/05/identity/claims/privatepersonalidentifier`
- `http://schemas.xmlsoap.org/ws/2005/05/identity/claims/spn`
- `http://schemas.xmlsoap.org/ws/2005/05/identity/claims/upn`
- `http://schemas.xmlsoap.org/ws/2009/09/identity/claims/actor`

These claims are restricted by default,
but aren't restricted if you have a [custom signing key](jwt-claims-customization#configure-a-custom-signing-key).
Avoid setting `acceptMappedClaims` in the app manifest.

- `http://schemas.microsoft.com/ws/2008/06/identity/claims/windowsaccountname`
- `http://schemas.microsoft.com/ws/2008/06/identity/claims/primarysid`
- `http://schemas.microsoft.com/ws/2008/06/identity/claims/primarygroupsid`
- `http://schemas.xmlsoap.org/ws/2005/05/identity/claims/sid`
- `http://schemas.xmlsoap.org/ws/2005/05/identity/claims/x500distinguishedname`

These claims are restricted by default,
but aren't restricted if you have a [custom signing key](jwt-claims-customization#configure-a-custom-signing-key):

- `http://schemas.xmlsoap.org/ws/2005/05/identity/claims/upn`
- `http://schemas.microsoft.com/ws/2008/06/identity/claims/role`

### Properties of the policy used for claims customization

To control the claims that are included and where the data comes from,
use the properties of the policy for claims customization.
Without a policy, the system issues tokens with the following claims:

- The core claim set.
- The basic claim set.
- Any [optional claims](optional-claims) that the application has chosen to receive.

Note

Claims in the core claim set are present in every token, regardless of what this property is set to.

| String | Data type | Summary |
| --- | --- | --- |
| **IncludeBasicClaimSet** | Boolean (True or False) | Determines whether the basic claim set is included in tokens affected by this policy. If set to True, all claims in the basic claim set are emitted in tokens affected by the policy. If set to False, claims in the basic claim set aren't in the tokens, unless they're individually added in the claims schema property of the same policy. |
| **ClaimsSchema** | JSON blob with one or more claim schema entries | Defines which claims are present in the tokens affected by the policy, in addition to the basic claim set and the core claim set. For each claim schema entry defined in this property, certain information is required. Specify where the data is coming from (**Value**, **Source/ID pair**, or **Source/ExtensionID pair**), and **Claim Type**, which is emitted as (**JWTClaimType** or **SamlClaimType**). |

#### Claim schema entry elements

- **Value** - Defines a static value as the data to be emitted in the claim.
- **SAMLNameForm**- Defines the value for the NameFormat attribute for this claim.
  If present, the allowed values are:
    - `urn:oasis:names:tc:SAML:2.0:attrname-format:unspecified`
    - `urn:oasis:names:tc:SAML:2.0:attrname-format:uri`
    - `urn:oasis:names:tc:SAML:2.0:attrname-format:basic`
- **Source/ID pair** - Defines where the data in the claim is sourced from.
- **Source/ExtensionID pair** - Defines the directory extension attribute where the data in the claim is sourced from.
  For more information, see [Using directory extension attributes in claims](schema-extensions).
- **Claim Type** - The **JwtClaimType** and **SamlClaimType**elements define
  which claim this claim schema entry refers to.
    - The **JwtClaimType** must contain the name of the claim to be emitted in JWTs.
    - The **SamlClaimType** must contain the URI of the claim to be emitted in SAML tokens.

Set the **Source** element to one of the values in the following table.

| Source value | Data in claim |
| --- | --- |
| `user` | Property on the User object. |
| `application` | Property on the application (client) service principal. |
| `resource` | Property on the resource service principal. |
| `audience` | Property on the service principal that is the audience of the token (either the client or resource service principal). |
| `company` | Property on the resource tenant's Company object. |
| `transformation` | Claims transformation. When you use this claim, the **TransformationID** element must be included in the claim definition. The **TransformationID** element must match the ID element of the transformation entry in the **ClaimsTransformation** property that defines how the data for the claim is generated. |

The ID element identifies the property on the source that provides the value for the claim.
The following table lists the values of the ID element for each value of Source.

| Source | ID | Description |
| --- | --- | --- |
| `user` | `surname` | The family name of the user. |
| `user` | `givenname` | The given name of the user. |
| `user` | `displayname` | The display name of the user. |
| `user` | `objectid` | The object ID of the user. |
| `user` | `mail` | The email address of the user. |
| `user` | `userprincipalname` | The user principal name of the user. |
| `user` | `department` | The department of the user. |
| `user` | `onpremisessamaccountname` | The on-premises SAM account name of the user. |
| `user` | `netbiosname` | The NetBios name of the user. |
| `user` | `dnsdomainname` | The DNS domain name of the user. |
| `user` | `onpremisesecurityidentifier` | The on-premises security identifier of the user. |
| `user` | `companyname` | The organization name of the user. |
| `user` | `streetaddress` | The street address of the user. |
| `user` | `postalcode` | The postal code of the user. |
| `user` | `preferredlanguage` | The preferred language of the user. |
| `user` | `onpremisesuserprincipalname` | The on-premises UPN of the user. When you use an alternate ID, the on-premises attribute `userPrincipalName` is synchronized with the `onPremisesUserPrincipalName` attribute. This attribute is only available when Alternate ID is configured. |
| `user` | `mailnickname` | The mail nickname of the user. |
| `user` | `extensionattribute1` | Extension attribute 1. |
| `user` | `extensionattribute2` | Extension attribute 2. |
| `user` | `extensionattribute3` | Extension attribute 3. |
| `user` | `extensionattribute4` | Extension attribute 4. |
| `user` | `extensionattribute5` | Extension attribute 5. |
| `user` | `extensionattribute6` | Extension attribute 6. |
| `user` | `extensionattribute7` | Extension attribute 7. |
| `user` | `extensionattribute8` | Extension attribute 8. |
| `user` | `extensionattribute9` | Extension attribute 9. |
| `user` | `extensionattribute10` | Extension attribute 10. |
| `user` | `extensionattribute11` | Extension attribute 11. |
| `user` | `extensionattribute12` | Extension attribute 12. |
| `user` | `extensionattribute13` | Extension attribute 13. |
| `user` | `extensionattribute14` | Extension attribute 14. |
| `user` | `extensionattribute15` | Extension attribute 15. |
| `user` | `othermail` | The other mail of the user. |
| `user` | `country` | The country/region of the user. |
| `user` | `city` | The city of the user. |
| `user` | `state` | The state of the user. |
| `user` | `jobtitle` | The job title of the user. |
| `user` | `employeeid` | The employee ID of the user. |
| `user` | `facsimiletelephonenumber` | The facsimile telephone number of the user. |
| `user` | `assignedroles` | The list of app roles assigned to the user. |
| `user` | `accountEnabled` | Indicates whether the user account is enabled. |
| `user` | `consentprovidedforminor` | Indicates whether consent was provided for a minor. |
| `user` | `createddatetime` | The date and time that the user account was created. |
| `user` | `creationtype` | Indicates how the user account was creation. |
| `user` | `lastpasswordchangedatetime` | The last date and time that the password was changed. |
| `user` | `mobilephone` | The mobile phone of the user. |
| `user` | `officelocation` | The office location of the user. |
| `user` | `onpremisesdomainname` | The on-premises domain name of the user. |
| `user` | `onpremisesimmutableid` | The on-premises immutable ID of the user. |
| `user` | `onpremisessyncenabled` | Indicates whether on-premises sync is enabled. |
| `user` | `preferreddatalocation` | Defines the preferred data location of the user. |
| `user` | `proxyaddresses` | The proxy addresses of the user. |
| `user` | `usertype` | The type of user account. |
| `user` | `telephonenumber` | The business or office phones of the user. |
| `application`, `resource`, `audience` | `displayname` | The display name of the object. |
| `application`, `resource`, `audience` | `objectid` | The ID of the object. |
| `application`, `resource`, `audience` | `tags` | The service principal tag of the object. |
| `company` | `tenantcountry` | The country/region of the tenant. |

The only available multi-valued claim sources on a user object are multi-valued extension attributes
that have been synced from Active Directory Connect.
Other properties, such as `othermails` and `tags`,
are multi-valued but only one value is emitted when selected as a source.

Names and URIs of claims in the restricted claim set can't be used for the claim type elements.

#### Group Filter

- **String** - GroupFilter
- **Data type:** - JSON blob
- **Summary** - Use this property to apply a filter on the user’s groups to be included in the group claim.
  This property can be a useful means of reducing the token size.
- **MatchOn:** - Identifies the group attribute on which to apply the filter.
  Set the **MatchOn**property to one of the following values:
    - `displayname` - The group display name.
    - `samaccountname` - The on-premises SAM account name.
- **Type** - Defines the type of filter applied to the attribute selected by the **MatchOn** property.
  Set the **Type**property to one of the following values:
    - `prefix` - Include groups where the **MatchOn** property starts with the provided **Value** property.
    - `suffix` Include groups where the **MatchOn** property ends with the provided **Value** property.
    - `contains` - Include groups where the **MatchOn** property contains with the provided **Value** property.

#### Claims transformation

- **String** - ClaimsTransformation
- **Data type** - JSON blob, with one or more transformation entries
- **Summary** - Use this property to apply common transformations to source data to generate the output data
  for claims specified in the Claims Schema.
- **ID** - References the transformation entry in the TransformationID Claims Schema entry.
  This value must be unique for each transformation entry within this policy.
- **TransformationMethod** - Identifies the operation that's performed to generate the data for the claim.

Based on the method chosen, a set of inputs and outputs is expected.
Define the inputs and outputs by using the **InputClaims**, **InputParameters** and **OutputClaims** elements.

| TransformationMethod | Expected input | Expected output | Description |
| --- | --- | --- | --- |
| **Join** | string1, string2, separator | output claim | Joins input strings by using a separator in between. For example, string1:`foo@bar.com` , string2:`sandbox` , separator:`.` results in output claim:`foo@bar.com.sandbox`. |
| **ExtractMailPrefix** | Email or UPN | extracted string | Extension attributes 1-15 or any other directory extensions, which store a UPN or email address value for the user. For example, `johndoe@contoso.com`. Extracts the local part of an email address. For example, mail:`foo@bar.com` results in output claim:`foo`. If no @ sign is present, then the original input string is returned. |
| **ToLowercase()** | string | output string | Converts the characters of the selected attribute into lowercase characters. |
| **ToUppercase()** | string | output string | Converts the characters of the selected attribute into uppercase characters. |
| **RegexReplace()** |  |  | RegexReplace() transformation accepts as input parameters:- Parameter 1: a user attribute as regex input- An option to trust the source as multivalued- Regex pattern- Replacement pattern. The replacement pattern may contain static text format along with a reference that points to regex output groups and more input parameters. |

- **InputClaims** - Used to pass the data from a claim schema entry to a transformation.
  It has three attributes: **ClaimTypeReferenceId**, **TransformationClaimType** and **TreatAsMultiValue**.
    - **ClaimTypeReferenceId** - Joined with the ID element of the claim schema entry to find the appropriate input
      claim.
    - **TransformationClaimType** Gives a unique name to this input.
      This name must match one of the expected inputs for the transformation method.
    - **TreatAsMultiValue** is a Boolean flag that indicates whether the transform should be applied to all values
      or just the first.
      By default, transformations are only applied to the first element in a multi-value claim.
      Setting this value to true ensures it's applied to all.
      ProxyAddresses and groups are two examples for input claims that you would likely want to treat
      as a multi-value claim.
- **InputParameters** - Passes a constant value to a transformation.
  It has two attributes: **Value** and **ID**.
    - **Value** is the actual constant value to be passed.
    - **ID** is used to give a unique name to the input.
      The name must match one of the expected inputs for the transformation method.
- **OutputClaims** - Holds the data generated by a transformation, and ties it to a claim schema entry.
  It has two attributes: **ClaimTypeReferenceId** and **TransformationClaimType**.
    - **ClaimTypeReferenceId** is joined with the ID of the claim schema entry to find the appropriate output claim.
    - **TransformationClaimType** is used to give a unique name to the output.
      The name must match one of the expected outputs for the transformation method.

#### Exceptions and restrictions

**SAML NameID and UPN** - The attributes from which you source the NameID and UPN values,
and the claims transformations that are permitted, are limited.
Custom claim provider attributes cannot be used as NameID source in Microsoft Entra ID SAML SSO.

| Source | ID | Description |
| --- | --- | --- |
| `user` | `mail` | The email address of the user. |
| `user` | `userprincipalname` | The user principal name of the user. |
| `user` | `onpremisessamaccountname` | On-premises Sam Account Name |
| `user` | `employeeid` | The employee ID of the user. |
| `user` | `telephonenumber` | The business or office phones of the user. |
| `user` | `extensionattribute1` | Extension attribute 1. |
| `user` | `extensionattribute2` | Extension attribute 2. |
| `user` | `extensionattribute3` | Extension attribute 3. |
| `user` | `extensionattribute4` | Extension attribute 4. |
| `user` | `extensionattribute5` | Extension attribute 5. |
| `user` | `extensionattribute6` | Extension attribute 6. |
| `user` | `extensionattribute7` | Extension attribute 7. |
| `user` | `extensionattribute8` | Extension attribute 8. |
| `user` | `extensionattribute9` | Extension Attribute 9. |
| `user` | `extensionattribute10` | Extension attribute 10. |
| `user` | `extensionattribute11` | Extension attribute 11. |
| `user` | `extensionattribute12` | Extension attribute 12. |
| `user` | `extensionattribute13` | Extension attribute 13. |
| `user` | `extensionattribute14` | Extension attribute 14. |
| `User` | `extensionattribute15` | Extension attribute 15. |

The transformation methods listed in the following table are allowed for SAML NameID.

| TransformationMethod | Restrictions |
| --- | --- |
| **ExtractMailPrefix** | None |
| **Join** | The suffix being joined must be a verified domain of the resource tenant. |

#### Issuer With Application ID

- **String** - issuerWithApplicationId
- **Data type**- Boolean (True or False)
    - If set to `True`, the application ID is added to the issuer claim in tokens affected by the policy.
    - If set to `False`, the application ID isn't added to the issuer claim in tokens affected by the policy. (default)
- **Summary** - Enables the application ID to be included in the issuer claim.
  Ensures that multiple instances of the same application have a unique claim value for each instance.
  This setting is ignored if a custom signing key isn't configured for the application.

#### Audience Override

- **String** - audienceOverride
- **Data type** - String
- **Summary** - Enables you to override the audience claim sent to the application.
  The value provided must be a valid absolute URI.
  This setting is ignored if no custom signing key is configured for the application.

---

### title: ID token claims reference - Microsoft identity platform | Microsoft Learn canonicalUrl: https://learn.microsoft.com/en-us/entra/identity-platform/id-token-claims-reference

## ID token claims reference - Microsoft identity platform | Microsoft Learn

ID tokens are [JSON web tokens (JWT)](https://wikipedia.org/wiki/JSON_Web_Token).
The v1.0 and v2.0 ID tokens have differences in the information they carry.
The version is based on the endpoint from where it was requested.
While existing applications likely use the Azure AD v1.0 endpoint, new applications should use the v2.0 endpoint.

- v1.0: `https://login.microsoftonline.com/common/oauth2/authorize`
- v2.0: `https://login.microsoftonline.com/common/oauth2/v2.0/authorize`

All JWT claims listed in the following sections appear in both v1.0 and v2.0 tokens unless stated otherwise.
ID tokens consist of a header, payload, and signature.
The header and signature are used to verify the authenticity of the token,
while the payload contains the information about the user requested by your client.

### Header claims

The following table shows header claims present in ID tokens.

| Claim | Format | Description |
| --- | --- | --- |
| `typ` | String - always "JWT" | Indicates that the token is a JWT token. |
| `alg` | String | Indicates the algorithm that was used to sign the token. For example: "RS256" |
| `kid` | String | Specifies the thumbprint for the public key that can be used to validate the token's signature. Emitted in both v1.0 and v2.0 ID tokens. |
| `x5t` | String | Functions the same (in use and value) as `kid`. `x5t` is a legacy claim emitted only in v1.0 ID tokens for compatibility purposes. |

### Payload claims

The following table shows the claims that are in most ID tokens by default (except where noted).
However, your app can use [optional claims](optional-claims) to request more claims in the ID token.
Optional claims can range from the `groups` claim to information about the user's name.

| Claim | Format | Description |
| --- | --- | --- |
| `aud` | String, an App ID GUID | Identifies the intended recipient of the token. In `id_tokens`, the audience is your app's Application ID, assigned to your app in the Azure portal. This value should be validated. The token should be rejected if it fails to match your app's Application ID. |
| `iss` | String, an issuer URI | Identifies the issuer, or "authorization server" that constructs and returns the token. It also identifies the tenant for which the user was authenticated. If the token was issued by the v2.0 endpoint, the URI ends in `/v2.0`. The GUID that indicates that the user is a consumer user from a Microsoft account is `9188040d-6c67-4c5b-b112-36a304b66dad`. Your app should use the GUID portion of the claim to restrict the set of tenants that can sign in to the app, if applicable. |
| `iat` | int, a Unix timestamp | Indicates when the authentication for the token occurred. |
| `idp` | String, usually an STS URI | Records the identity provider that authenticated the subject of the token. This value is identical to the value of the issuer claim unless the user account isn't in the same tenant as the issuer - guests, for instance. If the claim isn't present, it means that the value of `iss` can be used instead. For personal accounts being used in an organizational context (for instance, a personal account invited to a tenant), the `idp` claim may be 'live.com' or an STS URI containing the Microsoft account tenant `9188040d-6c67-4c5b-b112-36a304b66dad`. This claim is emitted in federated domain scenarios involving guests users and should always be sent in managed domain scenarios. |
| `nbf` | int, a Unix timestamp | Identifies the time before which the JWT can't be accepted for processing. |
| `exp` | int, a Unix timestamp | Identifies the expiration time on or after which the JWT can't be accepted for processing. In certain circumstances, a resource may reject the token before this time. For example, if a change in authentication is required or a token revocation has been detected. |
| `c_hash` | String | The code hash is included in ID tokens only when the ID token is issued with an OAuth 2.0 authorization code. It can be used to validate the authenticity of an authorization code. To understand how to do this validation, see the [OpenID Connect specification](https://openid.net/specs/openid-connect-core-1_0.html#HybridIDToken). This claim isn't returned on ID tokens from the /token endpoint. |
| `at_hash` | String | The access token hash is included in ID tokens only when the ID token is issued from the `/authorize` endpoint with an OAuth 2.0 access token. It can be used to validate the authenticity of an access token. To understand how to do this validation, see the [OpenID Connect specification](https://openid.net/specs/openid-connect-core-1_0.html#HybridIDToken). This claim isn't returned on ID tokens from the `/token` endpoint. |
| `aio` | Opaque String | An internal claim that's used to record data for token reuse. Should be ignored. |
| `preferred_username` | String | The primary username that represents the user. It could be an email address, phone number, or a generic username without a specified format. Its value is mutable and might change over time. Since it's mutable, this value can't be used to make authorization decisions. It can be used for username hints and in human-readable UI as a username. The `profile` scope is required to receive this claim. Present only in v2.0 tokens. |
| `email` | String | Present by default for guest accounts that have an email address. Your app can request the email claim for managed users (from the same tenant as the resource) using the `email`[optional claim](optional-claims). This value isn't guaranteed to be correct and is mutable over time. Never use it for authorization or to save data for a user. If you require an addressable email address in your app, request this data from the user directly by using this claim as a suggestion or prefill in your UX. On the v2.0 endpoint, your app can also request the `email` OpenID Connect scope - you don't need to request both the optional claim and the scope to get the claim. |
| `name` | String | The `name` claim provides a human-readable value that identifies the subject of the token. The value isn't guaranteed to be unique, it can be changed, and should be used only for display purposes. The `profile` scope is required to receive this claim. |
| `nonce` | String | The nonce matches the parameter included in the original authorize request to the IDP. If it doesn't match, your application should reject the token. |
| `oid` | String, a GUID | The immutable identifier for an object, in this case, a user account. This ID uniquely identifies the user across applications - two different applications signing in the same user receives the same value in the `oid` claim. Microsoft Graph returns this ID as the `id` property for a user account. Because the `oid` allows multiple apps to correlate users, the `profile` scope is required to receive this claim. If a single user exists in multiple tenants, the user contains a different object ID in each tenant - they're considered different accounts, even though the user logs into each account with the same credentials. The `oid` claim is a GUID and can't be reused. |
| `roles` | Array of strings | The set of roles that were assigned to the user who is logging in. |
| `rh` | Opaque String | An internal claim used to revalidate tokens. Should be ignored. |
| `sub` | String | The subject of the information in the token. For example, the user of an app. This value is immutable and can't be reassigned or reused. The subject is a pairwise identifier and is unique to an application ID. If a single user signs into two different apps using two different client IDs, those apps receive two different values for the subject claim. You may or may not want two values depending on your architecture and privacy requirements. |
| `tid` | String, a GUID | Represents the tenant that the user is signing in to. For work and school accounts, the GUID is the immutable tenant ID of the organization that the user is signing in to. For sign-ins to the personal Microsoft account tenant (services like Xbox, Teams for Life, or Outlook), the value is `9188040d-6c67-4c5b-b112-36a304b66dad`. |
| `sid` | String, a GUID | Represents a unique identifier for a session and will be generated when a new session is established. |
| `unique_name` | String | Only present in v1.0 tokens. Provides a human readable value that identifies the subject of the token. This value isn't guaranteed to be unique within a tenant and should be used only for display purposes. |
| `uti` | String | Token identifier claim, equivalent to `jti` in the JWT specification. Unique, per-token identifier that is case-sensitive. |
| `ver` | String, either 1.0 or 2.0 | Indicates the version of the ID token. |
| `hasgroups` | Boolean | If present, always true, denoting the user is in at least one group. Indicates that the client should use the Microsoft Graph API to determine the user's groups (`https://graph.microsoft.com/v1.0/users/{userID}/getMemberObjects`). |
| `groups:src1` | JSON object | For token requests that aren't limited in length (see `hasgroups`) but still too large for the token, a link to the full groups list for the user is included. For JWTs as a distributed claim, for SAML as a new claim in place of the `groups` claim. **Example JWT Value**: `"groups":"src1"``"_claim_sources`: `"src1" : { "endpoint" : "https://graph.microsoft.com/v1.0/users/{userID}/getMemberObjects" }` For more info, see Groups overage claim. |

### Use claims to reliably identify a user

When identifying a user, it's critical to use information that remains constant and unique across time.
Legacy applications sometimes use fields like the email address, phone number, or UPN.
All of these fields can change over time, and can also be reused over time.
For example, when an employee changes their name,
or an employee is given an email address that matches that of a previous, no longer present employee.
Your application mustn't use human-readable data to identify a user.
You can use extension claims provided by Microsoft, such as the `sub` and `oid` claims.

To correctly store information per-user, use `sub` or `oid` alone
(which as GUIDs are unique), with `tid` used for routing or sharding if needed.
If you need to share data across services,
`oid` and `tid` is best as all apps get the same `oid` and `tid` claims for a user acting in a tenant.
The `sub` claim is a pair-wise value that's unique.
The value is based on a combination of the token recipient, tenant, and user.
Two apps that request ID tokens for a user receive different `sub` claims, but the same `oid` claims for that user.

Note

Don't use the `idp` claim to store information about a user in an attempt to correlate users across tenants.
It doesn't work, as the `oid` and `sub` claims for a user change across tenants, by design,
to ensure that applications can't track users across tenants.

Guest scenarios, where a user is homed in one tenant, and authenticates in another,
should treat the user as if they're a brand new user to the service.
Your documents and privileges in one tenant shouldn't apply in another tenant.
This restriction is important to prevent accidental data leakage across tenants, and enforcement of data lifecycles.
Evicting a guest from a tenant should also remove their access to the data they created in that tenant.

### Groups overage claim

To ensure that the token size doesn't exceed HTTP header size limits,
the number of object IDs that it includes in the `groups` claim is limited.
If a user is a member of more groups than the overage limit
(150 for SAML tokens, 200 for JWT tokens), the groups claim isn't included in the token.
Instead, it includes an overage claim in the token
that indicates to the application to query the Microsoft Graph API to retrieve the user's group membership.

```json
{
  ...
  "_claim_names": {
   "groups": "src1"
    },
    {
  "_claim_sources": {
    "src1": {
        "endpoint":"[Url to get this user's group membership from]"
        }
       }
     }
  ...
}
```

---

### title: Optional claims reference - Microsoft identity platform | Microsoft Learn canonicalUrl: https://learn.microsoft.com/en-us/entra/identity-platform/optional-claims-reference

## Optional claims reference - Microsoft identity platform | Microsoft Learn

You can use optional claims to:

- Select claims to include in tokens for your application.
- Change the behavior of certain claims that the Microsoft identity platform returns in tokens.
- Add and access custom claims for your application.

While optional claims are supported in both v1.0 and v2.0 format tokens and SAML tokens,
they provide most of their value when moving from v1.0 to v2.0.
In the Microsoft identity platform, smaller token sizes are used to ensure optimal performance by clients.
As a result, several claims formerly included in the access and ID tokens are no longer present in v2.0 tokens
and must be asked for specifically on a per-application basis.

| Account Type | v1.0 tokens | v2.0 tokens |
| --- | --- | --- |
| Personal Microsoft account | N/A | Supported |
| Microsoft Entra account | Supported | Supported |

### v1.0 and v2.0 optional claims set

The set of optional claims available by default for applications to use are listed in the following table.
You can use custom data in extension attributes and directory extensions to add optional claims for your application.
When you add claims to the access token, the claims apply to access tokens requested *for* the application
(a web API), not claims requested *by* the application.
No matter how the client accesses your API,
the right data is present in the access token that's used to authenticate against your API.

Note

The majority of these claims can be included in JWTs for v1.0 and v2.0 tokens, but not SAML tokens,
except where noted in the Token Type column.
Consumer accounts support a subset of these claims, marked in the User Type column.
Many of the claims listed don't apply to consumer users (they have no tenant, so `tenant_ctry` has no value).

The following table lists the v1.0 and v2.0 optional claim set.

| Name | Description | Token Type | User Type | Notes |
| --- | --- | --- | --- | --- |
| `acct` | Users account status in tenant | JWT, SAML |  | If the user is a member of the tenant, the value is `0`. If they're a guest, the value is `1`. |
| `acrs` | Auth Context IDs | JWT | Microsoft Entra ID | Indicates the Auth Context IDs of the operations that the bearer is eligible to perform. Auth Context IDs can be used to trigger a demand for step-up authentication from within your application and services. Often used along with the `xms_cc` claim. |
| `auth_time` | Time when the user last authenticated. | JWT |  |  |
| `ctry` | User's country/region | JWT |  | This claim is returned if it's present and the value of the field is a standard two-letter country/region code, such as FR, JP, SZ, and so on. |
| `email` | The reported email address for this user | JWT, SAML | MSA, Microsoft Entra ID | This value is included by default if the user is a guest in the tenant. For managed users (the users inside the tenant), it must be requested through this optional claim or, on v2.0 only, with the OpenID scope. This value isn't guaranteed to be correct, and is mutable over time - never use it for authorization or to save data for a user. For more information, see [Validate the user has permission to access this data](access-tokens). If you require an addressable email address in your app, request this data from the user directly, using this claim as a suggestion or prefill in your UX. |
| `fwd` | IP address | JWT |  | Adds the original address of the requesting client (when inside a VNET). |
| `groups` | Optional formatting for group claims | JWT, SAML |  | The `groups` claim is used with the GroupMembershipClaims setting in the [application manifest](reference-app-manifest), which must be set as well. |
| `idtyp` | Token type | JWT access tokens | Special: only in app-only access tokens | The value is `app` when the token is an app-only token. This claim is the most accurate way for an API to determine if a token is an app token or an app+user token. |
| `login_hint` | Login hint | JWT | MSA, Microsoft Entra ID | An opaque, reliable login hint claim that's base 64 encoded. Don't modify this value. This claim is the best value to use for the `login_hint` OAuth parameter in all flows to get SSO. It can be passed between applications to help them silently SSO as well - application A can sign in a user, read the `login_hint` claim, and then send the claim and the current tenant context to application B in the query string or fragment when the user selects on a link that takes them to application B. To avoid race conditions and reliability issues, the `login_hint` claim *doesn't* include the current tenant for the user, and defaults to the user's home tenant when used. In a guest scenario where the user is from another tenant, a tenant identifier must be provided in the sign-in request. and pass the same to apps you partner with. This claim is intended for use with your SDK's existing `login_hint` functionality, however that it exposed. |
| `tenant_ctry` | Resource tenant's country/region | JWT |  | Same as `ctry` except set at a tenant level by an admin. Must also be a standard two-letter value. |
| `tenant_region_scope` | Region of the resource tenant | JWT |  |  |
| `upn` | UserPrincipalName | JWT, SAML |  | An identifier for the user that can be used with the `username_hint` parameter. Not a durable identifier for the user and shouldn't be used for authorization or to uniquely identity user information (for example, as a database key). Instead, use the user object ID (`oid`) as a database key. For more information, see [Secure applications and APIs by validating claims](claims-validation). Users signing in with an [alternate login ID](../identity/authentication/howto-authentication-use-email-signin) shouldn't be shown their User Principal Name (UPN). Instead, use the following ID token claims for displaying sign-in state to the user: `preferred_username` or `unique_name` for v1 tokens and `preferred_username` for v2 tokens. Although this claim is automatically included, you can specify it as an optional claim to attach other properties to modify its behavior in the guest user case. You should use the `login_hint` claim for `login_hint` use - human-readable identifiers like UPN are unreliable. |
| `verified_primary_email` | Sourced from the user's PrimaryAuthoritativeEmail | JWT |  |  |
| `verified_secondary_email` | Sourced from the user's SecondaryAuthoritativeEmail | JWT |  |  |
| `vnet` | VNET specifier information. | JWT |  |  |
| `xms_cc` | Client Capabilities | JWT | Microsoft Entra ID | Indicates whether the client application that acquired the token is capable of handling claims challenges. It's often used along with claim `acrs`. This claim is commonly used in Conditional Access and Continuous Access Evaluation scenarios. The resource server or service application that the token is issued for controls the presence of this claim in a token. A value of `cp1` in the access token is the authoritative way to identify that a client application is capable of handling a claims challenge. For more information, see [Claims challenges, claims requests and client capabilities](claims-challenge?tabs=dotnet). |
| `xms_edov` | Boolean value indicating whether the user's email domain owner has been verified. | JWT |  | An email is considered to be domain verified if it belongs to the tenant where the user account resides and the tenant admin has done verification of the domain. Also, the email must be from a Microsoft account (MSA), a Google account, or used for authentication using the one-time passcode (OTP) flow. Facebook and SAML/WS-Fed accounts **do not** have verified domains. For this claim to be returned in the token, the presence of the `email` claim is required. |
| `xms_pdl` | Preferred data location | JWT |  | For Multi-Geo tenants, the preferred data location is the three-letter code showing the geographic region the user is in. For more information, see the [Microsoft Entra Connect documentation about preferred data location](../identity/hybrid/connect/how-to-connect-sync-feature-preferreddatalocation). |
| `xms_pl` | User preferred language | JWT |  | The user's preferred language, if set. Sourced from their home tenant, in guest access scenarios. Formatted LL-CC ("en-us"). |
| `xms_tpl` | Tenant preferred language | JWT |  | The resource tenant's preferred language, if set. Formatted LL ("en"). |
| `ztdid` | Zero-touch Deployment ID | JWT |  | The device identity used for `Windows AutoPilot`. |

Warning

Never use `email` or `upn` claim values to store or determine
whether the user in an access token should have access to data.
Mutable claim values like these can change over time, making them insecure and unreliable for authorization.

### v2.0-specific optional claims set

These claims are always included in v1.0 tokens, but not included in v2.0 tokens unless requested.
These claims are only applicable for JWTs (ID tokens and access tokens).

| JWT Claim | Name | Description | Notes |
| --- | --- | --- | --- |
| `ipaddr` | IP Address | The IP address the client logged in from. |  |
| `onprem_sid` | On-premises Security Identifier |  |  |
| `pwd_exp` | Password Expiration Time | The number of seconds after the time in the `iat` claim at which the password expires. This claim is only included when the password is expiring soon (as defined by "notification days" in the password policy). |  |
| `pwd_url` | Change Password URL | A URL that the user can visit to change their password. This claim is only included when the password is expiring soon (as defined by "notification days" in the password policy). |  |
| `in_corp` | Inside Corporate Network | Signals if the client is logging in from the corporate network. If they're not, the claim isn't included. | Based off of the [trusted IPs](../identity/authentication/howto-mfa-mfasettings#trusted-ips) settings in MFA. |
| `family_name` | Last Name | Provides the last name, surname, or family name of the user as defined in the user object. For example, `"family_name":"Miller"`. | Supported in MSA and Microsoft Entra ID. Requires the `profile` scope. |
| `given_name` | First name | Provides the first or "given" name of the user, as set on the user object. For example, `"given_name": "Frank"`. | Supported in MSA and Microsoft Entra ID. Requires the `profile` scope. |
| `upn` | User Principal Name | An identifier for the user that can be used with the `username_hint` parameter. Not a durable identifier for the user and shouldn't be used for authorization or to uniquely identity user information (for example, as a database key). For more information, see [Secure applications and APIs by validating claims](claims-validation). Instead, use the user object ID (`oid`) as a database key. Users signing in with an [alternate login ID](../identity/authentication/howto-authentication-use-email-signin) shouldn't be shown their User Principal Name (UPN). Instead, use the following `preferred_username` claim for displaying sign-in state to the user. | Requires the `profile` scope. |
| `amr` | Authentication Method Reference | Identifies how the subject of the token was authenticated. For the values that Microsoft Entra ID emits for each authentication method, see AMR values for Microsoft Entra authentication methods. |  |

### v1.0-specific optional claims set

Some of the improvements of the v2 token format are available to apps that use the v1 token format,
as they help improve security and reliability.
These improvements only apply to JWTs, not SAML tokens.

| JWT Claim | Name | Description | Notes |
| --- | --- | --- | --- |
| `aud` | Audience | Always present in JWTs, but in v1 access tokens it can be emitted in various ways - any appID URI, with or without a trailing slash, and the client ID of the resource. This randomization can be hard to code against when performing token validation. Use `additionalProperties` for this claim to ensure it's always set to the resource's client ID in v1 access tokens. | v1 JWT access tokens only |
| `preferred_username` | Preferred username | Provides the preferred username claim within v1 tokens. This claim makes it easier for apps to provide username hints and show human readable display names, regardless of their token type. It's recommended that you use this optional claim instead of using, `upn` or `unique_name`. | v1 ID tokens and access tokens |

#### `additionalProperties` of optional claims

Some optional claims can be configured to change the way the claim is returned.
These `additionalProperties` are mostly used to help migration of on-premises applications with different data
expectations.
For example, `include_externally_authenticated_upn_without_hash` helps with clients
that can't handle hash marks (`#`) in the UPN.

| Property name | `additionalProperty`name | Description |
| --- | --- | --- |
| `upn` |  | Can be used for both SAML and JWT responses, and for v1.0 and v2.0 tokens. |
|  | `include_externally_authenticated_upn` | Includes the guest UPN as stored in the resource tenant. For example, `foo_hometenant.com#EXT#@resourcetenant.com`. |
|  | `include_externally_authenticated_upn_without_hash` | Same as listed previously, except that the hash marks (`#`) are replaced with underscores (`_`), for example `foo_hometenant.com_EXT_@resourcetenant.com`. |
| `aud` |  | In v1 access tokens, this claim is used to change the format of the `aud` claim. This claim has no effect in v2 tokens or either version's ID tokens, where the `aud` claim is always the client ID. Use this configuration to ensure that your API can more easily perform audience validation. Like all optional claims that affect the access token, the resource in the request must set this optional claim, since resources own the access token. |
|  | `use_guid` | Emits the client ID of the resource (API) in GUID format as the `aud` claim always instead of it being runtime dependent. For example, if a resource sets this flag, and its client ID is `00001111-aaaa-2222-bbbb-3333cccc4444`, any app that requests an access token for that resource receives an access token with `aud` : `00001111-aaaa-2222-bbbb-3333cccc4444`. Without this claim set, an API could get tokens with an `aud` claim of `api://MyApi.com`, `api://MyApi.com/`, `api://myapi.com/AdditionalRegisteredField` or any other value set as an app ID URI for that API, and the client ID of the resource. |
| `idtyp` |  | This claim is used to get the type of token (app, user, device). By default it's only emitted for app-only tokens. Like all optional claims that affect the access token, the resource in the request must set this optional claim, since resources own the access token. |
|  | `include_user_token` | Emits the `idtyp` claim for users token. Without this optional additional property for the idtyp claim set, an API only gets the claim for app tokens. |

##### `additionalProperties` example

```json
"optionalClaims": {
    "idToken": [
        {
            "name": "upn",
            "essential": false,
            "additionalProperties": [
                "include_externally_authenticated_upn"
            ]
        }
    ]
}
```

This `optionalClaims` object causes the ID token returned to the client to include a `upn` claim with the other home
tenant and resource tenant information.
The `upn` claim is only changed in the token if the user is a guest in the tenant
(that uses a different IDP for authentication).

### AMR values for Microsoft Entra authentication methods

The `amr` (authentication method references) claim identifies how the user authenticated.
The `amr` claim is sent by default for Salesforce applications, so no configuration change is required for those apps.
For all other SAML applications, the application administrator must add the optional `amr` claim with the
`include_granular_amr` additional property to the app registration to request AMR claims.
The `multipleauthn` and `mfa` values are emitted only when the user has completed MFA.

For SAML, see [authnmethodreferences](single-sign-on-saml-protocol#authnmethodreferences) for more details.

For OIDC, see the following table, which lists the `authnmethodsreferences` values that Microsoft Entra ID sends
for each authentication method:

| Microsoft Entra authentication method | OIDC v2.0 token claims |
| --- | --- |
| Password | `pwd` |
| Authenticator push | `rsa`, `ngcmfa`, `mfa` |
| Authenticator TOTP | `totp`, `mfa` |
| Hardware OATH token | `hotp`, `mfa` |
| Phone sign-in (passwordless Authenticator app) | `swk`, `rsa`, `mfa` |
| SMS | `sms`, `mfa` |
| Phone call | `tel`, `mfa` |
| Email | `emailotp`, `mfa` |
| FIDO2 security key (PRMFA) | `fido`, `mfa` |
| Passkey (device-bound) (PRMFA) | `fido`, `mfa` |
| Passkey (synced) (PRMFA) | `fido`, `mfa` |
| Windows Hello for Business (PRMFA) | `hwk`, `mfa`, `ngcmfa` |
| Certificate-based authentication (PRMFA for Multi-factor CBA) | `hwk` (Multi-factor CBA) or `x509` (Single factor CBA), `mfa`, `rsa` |
| Temporary Access Pass (TAP) | `otp`, `mfa` |
| Windows integrated authentication (Kerberos) | `wia` |
| Device based X509 authentication | `x509` |

Microsoft includes `x509` in the `amr` claim for both single-factor Certificate-Based Authentication (CBA)
and device-based X.509 authentication.
However, the presence of x509 alone does not qualify as phishing-resistant MFA (PRMFA).
To meet PRMFA requirements, the user must also complete an additional MFA factor,
which will be reflected by other authentication method indicators in the authentication context.
Microsoft Entra ID forwards the `amr` values sent from an external MFA provider along with the `amr` values
for the authentication methods performed in Microsoft Entra ID.
For more information, see
[Supported AMR claims](../identity/authentication/concept-authentication-external-method-provider#supported-amr-claims).
