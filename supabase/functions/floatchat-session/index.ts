// Exchange the main-branch updater's GitHub OIDC token for a scoped Storage session.
import { createRemoteJWKSet, jwtVerify } from 'npm:jose@6'
import { createClient } from 'npm:@supabase/supabase-js@2'

const url = Deno.env.get('SUPABASE_URL')!
const issuer = 'https://token.actions.githubusercontent.com'
const jwks = createRemoteJWKSet(new URL(issuer + '/.well-known/jwks'))
const repository = 'EklavyPatel/floatchat'
const ref = 'refs/heads/main'
const writerId = 'ab761319-ada7-48be-96b8-d2d19afaae7f'

Deno.serve(async request => {
  if (request.method !== 'POST') return new Response(null, {status: 405})
  const token = request.headers.get('Authorization')?.match(/^Bearer ([^ ]+)$/)?.[1]
  if (!token) return new Response(null, {status: 401})
  try {
    const {payload} = await jwtVerify(token, jwks, {
      issuer, audience: url + '/functions/v1/floatchat-session',
      algorithms: ['RS256'], maxTokenAge: '5m', requiredClaims: ['exp']
    })
    if (payload.repository_id !== '1494962114' || payload.repository !== repository ||
        payload.ref !== ref || !['push','workflow_dispatch','schedule'].includes(String(payload.event_name)) ||
        payload.workflow_ref !== repository + '/.github/workflows/argo.yml@' + ref ||
        (payload.job_workflow_ref && payload.job_workflow_ref !== payload.workflow_ref))
      return new Response(null, {status: 403})
  } catch {
    return new Response(null, {status: 401})
  }
  const client = createClient(url, Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')!, {
    auth: {persistSession: false, autoRefreshToken: false}
  })
  const {data: account} = await client.auth.admin.getUserById(writerId)
  if (!account.user?.email) return new Response(null, {status: 503})
  const {data: link} = await client.auth.admin.generateLink({type:'magiclink', email: account.user.email})
  if (!link.properties?.hashed_token || link.user?.id !== writerId) return new Response(null, {status: 503})
  const {data} = await client.auth.verifyOtp({token_hash:link.properties.hashed_token, type:'email'})
  if (data.user?.id !== writerId || !data.session) return new Response(null, {status: 503})
  return Response.json({access_token: data.session.access_token}, {headers:{'Cache-Control':'no-store'}})
})
