# ZZT answers to the discovery questions

**Synthetic.** ZZT is a made-up application, so nobody could be asked.
Every answer here was written for the walkthrough. None was found in a repository or a document.

Asked 2027-01-08, answered 2027-01-11.
Morgan Chen is the application owner.

| # | Question | Answer | Answered by |
| --- | --- | --- | --- |
| 1 | Does anything read the `ldap.*` settings in `apm9999999-zzt-facade-api`? | No. They are left over from the project template. | Morgan Chen |
| 2 | Are the three Kafka Connect files in `apm9999999-zzt-api` deployed? | No. They are from a trial that ended before release. No connector is running. | Morgan Chen |
| 3 | Do the API and the facade use the same Oracle database? | Yes. Both host names in an environment lead to one Oracle 19c database. "ZZT DB (Temp)" in the SDD is this database, which has to stay reachable from Azure until the data has moved. | Database Services |
| 4 | Does the registry, `apm9999999-zzt-eureka-server`, ask its clients to sign in? | No. The sign-in settings in its profiles are left over. It can be reached only from inside PCF. | PCF platform team |
| 5 | Where do the web server logs of `apm9999999-zzt-ui` go? | To the console. The static buildpack sends them there. | PCF platform team |
| 6 | Is `apm9999999-zzt-zuul-server` in production? | Yes, with the same two instances and 1 GB as the other environments. | PCF platform team |
| 7 | Is `apm9999999-zzt-restapi-client` in production? | No. The support team uses it to test in `system` and `uat`. | Morgan Chen |
| 8 | Can we have the gateway's access logs for one full month? | Requested on 2027-01-11. Not received. | PCF platform team |
| 9 | Which size does the API run at in `system`: the manifest's one instance or the build file's two? | One. Deployments use the manifest. | PCF platform team |
