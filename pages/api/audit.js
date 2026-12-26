import { neon } from '@neondatabase/serverless'
import { createRemoteJWKSet, jwtVerify } from 'jose'
const issuer = 'https://token.actions.githubusercontent.com'
const keys = createRemoteJWKSet(new URL(issuer + '/.well-known/jwks'))
const audience = 'https://no-claude-tracker.vercel.app/api/audit'
async function role(header) {
  if (!header?.startsWith('Bearer ')) return null
  try {
    const {payload:p} = await jwtVerify(header.slice(7),keys,{
      issuer,audience,algorithms:['RS256'],requiredClaims:['exp','iat']
    })
    if (p.ref !== 'refs/heads/main' || !['schedule','workflow_dispatch'].includes(p.event_name)) return null
    const workflow = name => p.repository + '/.github/workflows/' + name + '.yml@refs/heads/main'
    if (p.repository_id === '1509291943' && p.workflow_ref === workflow('audit')) return 'audit'
    if (p.repository_id === '1509291943' && p.workflow_ref === workflow('refresh')) return 'refresh'
  } catch {}
  return null
}
export default async function handler(req,res) {
  res.setHeader('Cache-Control','private, no-store')
  const access = await role(req.headers.authorization)
  if ((req.headers.authorization && !access) || (req.method !== 'GET' && access !== 'audit')) return res.status(403).end()
  if (!['GET','POST'].includes(req.method)) return res.status(405).end()
  try {
    const sql = neon(process.env.DATABASE_URL || process.env.POSTGRES_URL)
    if (access==='audit' && req.method==='GET') {
      await sql`CREATE TABLE IF NOT EXISTS license_census (id int PRIMARY KEY, version int NOT NULL, content jsonb NOT NULL)`
      await sql`INSERT INTO license_census VALUES (1,0,'{"processed":0,"hits":[]}'::jsonb) ON CONFLICT DO NOTHING`
    }
    if (req.method==='POST') {
      const d=req.body
      if (!Number.isSafeInteger(d?.version) || !Number.isSafeInteger(d.processed) ||
          d.listed+d.missingList!==d.processed || !Array.isArray(d.hits) || !Array.isArray(d.pending) ||
          (d.schema===2 && (!Array.isArray(d.retry) || !Number.isSafeInteger(d.retried) ||
            !Number.isSafeInteger(d.unverified) || (d.done && (d.retry.length || d.pending.length || d.next)))) ||
          !d.hits.every(id=>/^[\w.-]+(\/[\w.-]+)?$/.test(id))) return res.status(400).end()
      const changed=await sql`UPDATE license_census SET content=${JSON.stringify(d)}::jsonb,version=version+1
        WHERE id=1 AND version=${d.version} AND (
          (COALESCE((content->>'schema')::int,1)=1 AND
            ((content->>'processed')::int < ${d.processed} OR
              (${d.schema===2} AND (content->>'processed')::int = ${d.legacy?.processed ?? -1})))
          OR ((content->>'schema')::int=2 AND ${d.schema===2} AND
            ((content->>'processed')::int < ${d.processed} OR
              ((content->>'processed')::int = ${d.processed} AND (content->>'retried')::int < ${d.retried ?? 0})))
        ) RETURNING version`
      if (!changed.length) return res.status(409).end()
      return res.json({...d,version:changed[0].version})
    }
    const [row]=await sql`SELECT version,content FROM license_census WHERE id=1`
    const d=row.content
    if (access==='audit') return res.json({...d,version:row.version})
    if (access==='refresh') return res.json({hits:d.hits})
    const {processed,listed,missingList,withFiles,files,unread,started,updated,done}=d
    const extra=d.schema===2 ? {
      schema:2,legacyProcessed:d.legacy.processed,cards:d.cards,noDocs:d.noDocs,
      retryPending:d.retry.length,retried:d.retried,unverified:d.unverified
    } : {}
    return res.json({...extra,processed,listed,missingList,withFiles,files,unread,started,updated,done,matched:d.hits.length})
  } catch {return res.status(503).end()}
}
