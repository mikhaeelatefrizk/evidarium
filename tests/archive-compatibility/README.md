# Internet Archive transport compatibility

This integration test checks whether Evidarium can retrieve academic metadata through the publisher’s onion service. It accepts no user-supplied inputs. The application and the hosted search are unaffected.

1. Check that the [Internet Archive](https://archive.org/advancedsearch.php) still advertises the pinned HTTPS onion address. This ordinary HTTPS header request contains no keywords.
2. Start an in-memory [tor-js](https://github.com/ethereum/tor-js) client in the temporary Linux test runner. Require the [Tor Project check](https://check.torproject.org/api/ip) to return a Boolean true.
3. Ask the pinned HTTPS onion endpoint for one text about public libraries in the arXiv, PubMed Central or bioRxiv collections. Check the query echo, result count and record shape. Reject redirects or any attempt to substitute a regular web result. Do not open the item or save its contents.

The live job runs only on a push to the dedicated test branch in the public repository. It uses a standard hosted runner, read-only repository access and no application secrets. There is no server, visitor traffic, scheduled task, artifact upload or integration with production. A passing test demonstrates only the compatibility of the tested client and endpoint during that run.

For offline validation with Node.js 24, install from the lockfile with `npm ci --ignore-scripts --omit=optional`, then use `npm test`. These tests use simulated responses. The CI-only entry point refuses local execution.
