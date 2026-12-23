import { neon } from '@neondatabase/serverless'
import { timingSafeEqual } from 'node:crypto'
import snapshot from '../../snapshot.json'
export default async function handler(req,res){
 const db=process.env.DATABASE_URL||process.env.POSTGRES_URL
 const expected=Buffer.from('Bearer '+(process.env.SCAN_SECRET||''))
 const auth=Buffer.from(req.headers.authorization||'')
 const writer=!!process.env.SCAN_SECRET&&auth.length===expected.length&&timingSafeEqual(auth,expected)
 res.setHeader('Cache-Control','no-store')
 if(req.method!=='GET'&&!writer)return res.status(403).end()
 if(!db)return req.method==='GET'?res.json({...snapshot,storage:'snapshot'}):res.status(503).end()
 const sql=neon(db)
 try{
 if(req.method==='POST'){
 const d=req.body
 if(!Number.isSafeInteger(d.at)||!Array.isArray(d.rows)||d.history?.at(-1)?.[0]!==d.at)return res.status(400).end()
 await sql`CREATE TABLE IF NOT EXISTS license_tracker (id int PRIMARY KEY, stamp bigint NOT NULL, content jsonb NOT NULL)`
 await sql`INSERT INTO license_tracker VALUES (1,${d.at},${JSON.stringify(d)}::jsonb) ON CONFLICT(id) DO UPDATE SET stamp=excluded.stamp,content=excluded.content WHERE license_tracker.stamp<excluded.stamp`
 }else if(req.method!=='GET')return res.status(405).end()
 const [row]=await sql`SELECT content FROM license_tracker WHERE id=1`
 if(!row)throw Error()
 const state=row.content
 if(!writer)delete state.coverage.cursor
 return res.json({...state,storage:'postgres'})
 }catch{return !writer&&req.method==='GET'?res.json({...snapshot,storage:'snapshot'}):res.status(503).end()}
}
