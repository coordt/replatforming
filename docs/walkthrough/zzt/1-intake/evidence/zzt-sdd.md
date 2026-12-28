# ZZT Azure Solution Design
 
> Synthetic fixture. Identifiers and links are fictional; dates are shifted by one year. Technical characteristics preserve the source structure.
 
Access Certification Control Standard:
 
[Identity Access and Authentication Standard](https://docs.example.invalid/standard)
 
Generic Identity Control Standard:
 
[Identity Control Standard](https://docs.example.invalid/standard)
 
## KEY STAKEHOLDERS
 
### Key stakeholders Sign Off table
 
*Key stakeholders related to this solution, people that have provided input and will be required to approve the end solution for successful service delivery.*
 
| Stakeholder Name | Contact | Role | Signoff & Date |
| --- | --- | --- | --- |
| Alex Morgan | <AM201@example.invalid> | BU Chief Architect | |
| Taylor Reed | <TR104@example.invalid> | Technical Lead | |
| Morgan Chen | <MC103@example.invalid> | IT App Owner | |
 
## SOLUTION OVERVIEW
 
### Description of the overall solution
 
Treasury Pricing Desk (ZZT) is a new internal application that assists partners with submitting pricing requests and calculating prepayment charges. The updated solution uses Central Kubernetes Platform (CKP) for application runtime, Central APIM for API exposure, Azure Database for PostgreSQL Flexible Server for application data, Azure Key Vault for secrets, Azure Data Factory where required, and private connectivity to on-premises dependencies through ExpressRoute and approved firewall paths.
 
### Technical Success Criteria
 
The technical success criteria for this deployment should be defined and captured below.
 
| Success Criteria | Result |
| --- | --- |
| ZZT UI should be accessible with Custom Domain URL in ALL ENV | |
| ZZT APIs should be accessible via Central APIM | |
| ZZT API should be able to call Control M APIs | |
| ZZT API should be able to connect to on-prem OFSAA DB | |
| Cloud platform resources will be fully managed through Terraform in GitHub and have consistently successful pipeline runs that can create, destroy, and modify. | |
| Cloud application (microservice) resources will be terraformed in their individual repositories and have consistently successful pipeline runs that can create, destroy, and modify. | |
| All services will have health probes endpoints, logging, monitoring, alerts, and diagnostics in Azure for operational needs | |
 
### Technical Assumptions
 
| Assumption | Comments |
| --- | --- |
| Existing application code base is compatible with Azure Services to deploy the code to **Central Kubernetes Platform** | |
| All dependencies on REST APIs are accounted for | |
| All on-prem dependencies have been identified | |
| Central APIM will be used as replacement for Layer 7 | |
 
### Project Timeline
 
| Project Schedule | Dates |
| --- | --- |
| Expected Start Date | 10th May 5, 2024 |
| Expected Dev deployment Date | 30th July 2024 |
| Expected PROD deployment Date | 1st Sept 2024 |
| Next Steps (if any) | DEV/UAT/PROD deployments pending |
 
### Application Team Cloud Assessment
 
### Application GitHub Repo
 
GitHub Repo:
 
1. <https://code.example.invalid/example-org/apm9999999-ZZT-api>
2. <https://code.example.invalid/example-org/apm9999999-ZZT-facade-api/>
3. <https://code.example.invalid/example-org/apm9999999-ZZT-ui>
 
## AZURE SOLUTION ARCHITECTURE
 
The solution architecture that will be deployed: (brief synopsis)
 
- Subscriptions ( yet to be provided)
  - apm9999999-ZZT-d-subcr
  - apm9999999-ZZT-u-subcr
  - apm9999999-ZZT-p-subcr
- Regions: Central US
- Networking
  - NCW VNETs in Central US region with subnets for CKP/private ingress, Application Gateway, VM, PostgreSQL/private endpoint connectivity, Key Vault, and Azure Data Factory as shown in the updated diagram.
  - ExpressRoute (plus Azure and Colo firewalls) for traffic between Azure and the Example Financial Internal Network
- Compute
  - Central Kubernetes Platform (CKP)
- Storage
  - Azure Database for PostgreSQL - Flexible Server
- Operations (backup/monitoring/patching) if applicable
- Security
  - Azure Central APIM
  - App Registration with ClientId and Certificate
 
### Solution Diagram
 
Miro Link: [ZZT - Miro](https://design.example.invalid/zzt)
 
Synthetic solution diagram omitted from this text fixture.
 
### Deployment Patterns / Isolation Zone Pattern **(App Team / Platform Architect)**
 
| | |
| --- | --- |
| **Backstage Template.** | TBD |
| **Service Modules.** | <https://code.example.invalid/example-org/example-platform-azr-key-vault>, <https://code.example.invalid/example-org/example-platform-azr-storage-account>, <https://code.example.invalid/example-org/example-platform-azr-datafactory>, <https://code.example.invalid/example-org/example-platform-azr-application-gateway>, <https://code.example.invalid/example-org/example-platform-azr-subnets>, <https://code.example.invalid/example-org/example-platform-azr-azure-private-endpoint> |
| **Link to Isolation zone repository.** | |
 
### Design Decisions
 
List key design factors in solutioning the design
 
1. Private internal-only ZZT application deployed on CKP with Central APIM for API exposure and Azure Database for PostgreSQL Flexible Server for application data.
2. Application will follow an established PCF / Database to Azure migration pattern, preserving functional parity while modernizing the platforms.
3. Central Kubernetes Platform (CKP) is selected as the execution platform based on Example Financial guidance.
4. Azure Database selection was completed using the DB Decision Tree criteria.
5. Control-M will remain an on-premises integration dependency and will be accessed securely from Azure through approved network paths.
 
### Design Assumptions
 
| Assumption | Comments |
| --- | --- |
| EPV Vault will sink secrets to Azure Key Vault | |
| Example Financial Azure tenant can connect to on-prem Control-M and OFSAA FMZ DB | |
| App API will be onboarded by Central APIM | |
| App API can leverage Graph API for User search feature in application | |
 
### Decommissioned Services (if applicable)
 
| Resource type | Comments |
| --- | --- |
| ZZT PCF SPACE | |
| ZZT Oracle Database | |
 
### Access & Authentication
 
Description of how infra and app teams will login to access Azure resources/portal [Azure 4.0 Isolation Zones, Subscriptions, and Entra ID Groups - Enterprise Architecture and Consulting Solutions - Enterprise Confluence (example.invalid)](https://docs.example.invalid/standard)
 
- Azure RBAC roles needed – Isolation zone AD groups created through backstage
- Azure AD
- Active Directory
- SSO
- Service Principals
- Key Vaults
 
Design Decision(s)
List key design factors in solutioning the access requirements
 
1. ZZT Application will have a SSO with Azure AD Authentication and alligns with Platform Web Application Internal Only Application
 
### Naming Standards
 
Additional information on Azure Naming Conventions can be found on our Confluence site:
 
[Platform\_Azure\_Resource\_NamingStandards\_v1.2.docx](https://docs.example.invalid/reference)
 
*The following table sets out the naming convention this solution uses to ease administration.*
 
| | | |
| --- | --- | --- |
| Name Category | Description | Identifier |
| BU Name | The abbreviated name for the client/app | |
| Azure Region | An abbreviation for the Azure region | CUS |
| TLA | 3 letter acronym for the app determined at onboarding | |
 
### Azure Tagging
 
All Resources deployed in Azure will be mandated to be configured with the appropriate tags so that they can be easily identified for administration and billing purposes:
 
At a minimum the following tags will be enforced:
 
- [org:tla](https://docs.example.invalid/standard)
- [org:businessUnit](https://docs.example.invalid/standard)
- [org:costCenter](https://docs.example.invalid/standard)
- [org:dataCenter](https://docs.example.invalid/standard)
- [org:ecosystem](https://docs.example.invalid/standard)
- [org:environment](https://docs.example.invalid/standard)
- [org:appSvc](https://docs.example.invalid/standard)
 
Please see the Link for all updated Tags requirements :
 
[4.5 Cloud Foundation Team Tagging Strategy - Enterprise Architecture and Consulting Solutions - Confluence](https://docs.example.invalid/standard)[Tagging Azure and AWS](https://docs.example.invalid/standard) (firewall)
 
### Virtual Machine Instances & IaaS services
 
All instances will be deployed in the appropriate private tiered subnet as per the design. The following table lists the Azure Virtual Machine instances with their respective roles that need to be deployed in the Azure subscription and reflects the naming convention: (these are examples)
 
| Region | Cloud | TLA | Environment | Purpose (3) | Index (2) | Type | Resource Name | Hostname |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| | | | | | | | | |
 
### User Defined Routing
 
User Defined Routing (UDRs) will be implemented to force all traffic leaving the subnets through the Azure Firewall appliances. Inter-subnet traffic will not pass via the Azure Firewall.
 
Routes
 
List down below any other route for any subnet that is required for your resources besides the default ones.
 
| Subnet | Route | Address Prefix | Next Hop Type | Next Hop Address |
| --- | --- | --- | --- | --- |
| Subnet 1 | Default Internet traffic | 0.0.0.0/0 | Virtual appliance | VWAN firewall |
| Subnet 1 | Default Private traffic | 10.0.0.0/8 | Virtual appliance | VWAN firewall |
 
### Resiliency and Disaster Recovery (App Team)
 
Guidelines as to what the platform team provides versus what the application team will need to do to architect and deploy their app in a [Disaster Recovery scenario highlighted here](https://docs.example.invalid/standard)
 
Please describe in detail the following when the app will be deployed to Production:
 
| Tier | RTO Target | RPO Target | SLO Target | Multi Zone Req’d | Multi Region Req’d | Data Repl. Freq. | Acceptable Front & Middle Tier Resiliency | Acceptable D/B Resiliency Pattern | Added Estimated Cost for DR Tier |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Tier 4  ☒ | 72 hrs or less | Within 12 hrs + Backup restoration | >= 90% Monthly  downtime target:  72 hrs | No | No | Data backed up daily to second region | Restore via IaC | Backup | 0% (Reference point for increases) |
 
[Example Financial Cloud Resiliency & DR Standards: Enterprise Architecture & Consulting Solutions](https://docs.example.invalid/standard)
 
[Platform Team Resiliency Architecture](https://docs.example.invalid/standard)
 
### Monitoring
 
### Logging
 
[AZ4 Logging - LaaS (Logging as a Service) - Technology Infrastructure Services - Enterprise Confluence (example.invalid)](https://docs.example.invalid/standard)
 
All security logs will be sent to GTM log analytics workspace and along with it, Application logging will also be done.
 
### Backups
 
- What is the backup frequency? Standard Azure Example Financial Postgres Backup policy to be applied
- What is the retention period? Defined in ZZT APIM
 
### Resiliency RPO/RTO
 
[Resiliency - Technology Infrastructure Services - Enterprise Confluence (example.invalid)](https://docs.example.invalid/standard)
 
- What is the required RPO?
- What is the required RTO? < 72 Hours
 
## ISOLATION ZONE NETWORKING
 
**Required for PtB:** Size of Vnet, # of subnets
 
**Required during build time:** IP related information, TCP ports and firewall endpoints, NSG specific rules, Subnet delegations - all this will be required during build time
 
### Isolation Zone Parameters
 
It is mandatory to complete prior to Solution Design Document Signoff.
 
| | |
| --- | --- |
| RTO/RPO (0-2 hrs, 0-4 hrs, 0-12 hrs, 0-48 hrs and 0-72 hrs) | 0-72 hrs |
| Virtual Network Size (/26-/23) | /25 |
| Public or Private Facing | Private |
| APM Number | apm9999999 |
| Azure Primary DC: (centralus or uksouth) | CentralUS |
| Health Alert Notifications Email Address | ZZT-Support <ZZT-Support@example.invalid> |
 
### Azure Virtual Network
 
Design Decision(s)
 
VNET, subnet, and UDR design decisions
 
1. The solution will use a private VNET in Central US sized at /25.
2. Separate subnets will be used for HTTPS/private ingress, Application Gateway, VM, and PostgreSQL/private endpoint connectivity.
3. Outbound and private network traffic will follow approved routing through Azure Firewall/VWAN and Colo firewall paths for on-premises dependencies.
 
| VNET NAME | Location (AZ) | CIDR Block | DNS Servers |
| --- | --- | --- | --- |
| | | | 10.252.0.4 |
 
### Azure Subnets
 
| Subnet Name | Subnet address | Subnet Range | Number of addresses | Delegation | Description |
| --- | --- | --- | --- | --- | --- |
| https | /27 | | | | |
| appgw | /28 | | | | |
| vm | /29 | | | | |
| sql | /29 | | | | |
 
### On Prem to Azure Connectivity & Integration Points
 
ExpressRoute BGP routing will facilitate communication between Azure and On Prem resources.
 
#### On Premise Dependencies
 
The following networks and hosts will need to be reached from services in Azure.
 
| Service | IP Range/Hosts |
| --- | --- |
| Oracle  OFSAA DB | |
| Oracle  ZZT DB (Temp) | |
| Control M API | |
| AppMail | |
 
## DNS Zones & Records
 
Azure Private DNS zones will be used to resolve resource A records for Azure resources.
 
A Sub Zone will need to be created in InfoBlox for any new zones required which will then forward to the Azure Private DNS resolver service.
 
| Azure Resource | Azure PrivateLink DNS Zone Name | Existing | Record | Comment |
| --- | --- | --- | --- | --- |
| Key Vault | privatelink.vaultcore.azure.net | Yes | Keyvault001 | |
| Azure Database for PostgreSQL Flexible Server | privatelink.postgres.database.azure.com | Yes | | |
 
## Security
 
### Virtual Network Security
 
An Azure VNET will allow all traffic to flow between subnets within itself without restriction by default.
 
An Network Security Group (NSG) is basically an Access Control List (ACL) that either permits or denies traffic inbound or outbound to a subnet, and is comprised of several rules each with a priority weight, the higher the weight the less importance is given to the rule, for example rules with a priority weight of 100 are more important and a rule with a priority weight of 1000.
 
An NSG rule can be defined as an Allow or Deny rule, each rule must have a name.
 
### Network Security Groups
 
This section details the Network Security Groups that will be implemented.
 
List down below any NSG rule required for the subnets besides the default ones.
 
| NSG Name | Priority | Direction | Name | Source | Src Port | Dst | Dst Port | Protocol | Action |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| | 210 | Inbound | | | 443 | CKP/private ingress subnet | 443 | TCP | Allow |
| | 220 | Inbound | | | 8443 | CKP/App subnet | 8443 | TCP | Allow |
 
### Network Security Groups and Subnets association
 
The tables below detail Network Security Group to Subnet attachments:
 
| Subnet Name | Network Security Group |
| --- | --- |
| | |
 
### Data Security
 
Describe requirements for data security
 
- Disk Encryption – Using native disk encryption for VMs
- Encryption at rest/transit - Using native encryption at rest for storage/VMs. All traffic will be over HTTPS
 
| Design Decision (s) | List key design factors in solutioning the data security elements |
| --- | --- |
| | |
 
| SecuPi | List the integration with SecuPi |
| --- | --- |
| | |
 
| BYOK | If CMS is required, List vault name. location and access management |
| --- | --- |
| | |
 
### Data Platform
 
[The Data Lakehouse Architecture - Architecture Pattern - Enterprise Architecture and Consulting Solutions - Enterprise Confluence](https://docs.example.invalid/standard)
 
| Databricks - [1.0 - Databricks on Azure - Enterprise Architecture and Consulting Solutions - Enterprise Confluence](https://docs.example.invalid/standard) | Databricks integration |
| --- | --- |
| | |
 
| Snowflake - [2.0 - Snowflake - Enterprise Architecture and Consulting Solutions - Enterprise Confluence](https://docs.example.invalid/standard) | List Snowflake Accounts & Integration with external services |
| --- | --- |
| | |
 
### Exception to policies & governance
 
No Exceptions
 
### Azure Firewall
 
Azure FW rules for Ingress & Egress to/from the VNET (DEV, - UAT and Prod when available)
 
| Src | Dest | Port/Protocol | URLS/Resources/IPs | Comment |
| --- | --- | --- | --- | --- |
| | | | | |
 
### Colo Firewall
 
Checkpoint rules for North/South to/from the VNET (DEV, - UAT and Prod when available)
 
| **Src** | **Dest** | **Port /**  **Protocol** | **URLS/Resources/IPs** | **Comment** |
| --- | --- | --- | --- | --- |
| | | | | |
 
### Azure Policy
 
### WIZ Scanning
 
## Operations / Incident Response
 
### Platform operation and incident response
 
[Platform DevOps and Architecture On-Call Roster](https://docs.example.invalid/standard)
 
Link above is the Standard Operating Procedures and Incident response from Platform.
 
### TLA Incident Response Plan
 
## Risks
 
Describe risks associate with the technical architecture and/or deployment methodology:
 
### Operational & Security Risk
 
### Risk Mitigation Plan
 
## ESTIMATED COSTS
 
### Budgetary estimates of monthly spend to support architecture for all environments
 
- Azure IaaS
- Azure PaaS
- SaaS
- Licensing
 
### Estimated costs associated with the project

