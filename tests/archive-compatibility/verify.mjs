// One bounded integration test, exclusively in the application's public test
// branch. Never reads search terms, user data, external inputs or credentials.
import { run, pinnedURL } from './check.mjs'
import { createClient } from './client.mjs'

const ci=process.env
if (process.platform!=='linux' || process.versions.node.split('.')[0]!=='24' ||
    ci.GITHUB_ACTIONS!=='true' || ci.RUNNER_ENVIRONMENT!=='github-hosted' ||
    ci.GITHUB_REPOSITORY!=='mikhaeelatefrizk/evidarium' || ci.GITHUB_EVENT_NAME!=='push' ||
    ci.GITHUB_REF!=='refs/heads/evidarium-archive-test' || ci.GITHUB_RUN_ATTEMPT!=='1') {
  console.error('Offline guard. Live checks only run in the dedicated CI job.')
  process.exitCode=1
} else {
  // Authenticate the pinned onion endpoint against the publisher's HTTPS
  // advertisement. This HEAD request sends no query and never follows links.
  let report={stage:'publisher',torChecked:false,onionChecked:false}
  try {
    const response=await fetch('https://archive.org/advancedsearch.php',{
      method:'HEAD',redirect:'error',credentials:'omit',
      signal:AbortSignal.timeout(10000),
      headers:{'User-Agent':'Evidarium-Research/1.0'}
    })
    if(response.status===200 && response.headers.get('onion-location')===pinnedURL.split('?')[0]) {
      report=await run(createClient,AbortSignal.timeout(115000))
    } else {
      report.reason = response.status===200 ? 'publisher-address-mismatch' : 'http-'+response.status
    }
  } catch {
    report.reason='unavailable'
  }
  // Only pass/fail flags, stage, timings and coarse error categories enter logs.
  // End the dedicated process so no client or background task can persist.
  const ok=report.stage==='complete' && report.torChecked===true && report.onionChecked===true
  process.stdout.write(JSON.stringify(report)+'\n',()=>process.exit(ok?0:1))
}
