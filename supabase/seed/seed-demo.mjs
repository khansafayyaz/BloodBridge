import 'dotenv/config';
import { createClient } from '@supabase/supabase-js';

const url=process.env.SUPABASE_URL;
const serviceKey=process.env.SUPABASE_SERVICE_ROLE_KEY;
const password=process.env.DEMO_PASSWORD || 'Demo@12345';
if(!url||!serviceKey){console.error('Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in your local .env file.');process.exit(1);}
const admin=createClient(url,serviceKey,{auth:{autoRefreshToken:false,persistSession:false}});
const groups=['A+','A-','B+','B-','AB+','AB-','O+','O-'];
const donors=[
 ['Amina Shah','A+','Lahore','Gulberg'],['Hamza Ali','O+','Lahore','Johar Town'],['Sara Ahmed','B+','Lahore','DHA'],['Usman Raza','O-','Lahore','Model Town'],['Hira Malik','AB+','Lahore','Wapda Town'],['Bilal Khan','A-','Lahore','Garden Town'],
 ['Zoya Iqbal','B-','Islamabad','F-10'],['Daniyal Noor','O+','Islamabad','G-11'],['Maham Tariq','AB-','Islamabad','Blue Area'],['Ahmed Saeed','A+','Rawalpindi','Satellite Town'],['Fatima Aslam','O+','Rawalpindi','Bahria Town'],['Rayan Sheikh','B+','Rawalpindi','Saddar'],
 ['Noor Fatima','A+','Karachi','Gulshan-e-Iqbal'],['Saad Qureshi','O-','Karachi','Clifton'],['Eman Yousaf','AB+','Karachi','PECHS'],['Ibrahim Javed','B+','Faisalabad','D Ground'],['Laiba Hussain','O+','Faisalabad','Madina Town'],['Musa Farooq','A-','Multan','Cantt'],['Anaya Imran','B-','Multan','Shah Rukn-e-Alam'],['Taha Abbas','AB-','Peshawar','Hayatabad']
];
const requesters=[['Maryam Khalid','Lahore','Johar Town'],['Omar Farooq','Islamabad','G-10'],['Areeba Nadeem','Karachi','Gulshan-e-Iqbal'],['Danish Akram','Rawalpindi','Bahria Town']];
const existing=(await admin.auth.admin.listUsers({page:1,perPage:1000}));
if(existing.error)throw existing.error;
const byEmail=new Map(existing.data.users.map(u=>[u.email,u]));
// Each fictional account gets a distinct fictional number (donor numbers must be unique, FR-04).
let phoneSequence=0;
async function ensureUser(email,name,role,extra={}){
  let user=byEmail.get(email);
  if(!user){const {data,error}=await admin.auth.admin.createUser({email,password,email_confirm:true,user_metadata:{full_name:name,role,...extra}});if(error)throw error;user=data.user;byEmail.set(email,user);}
  const {error:passwordError}=await admin.auth.admin.updateUserById(user.id,{password});if(passwordError)throw passwordError;
  const profile={id:user.id,full_name:name,phone:'+92 300 '+String(1000001+phoneSequence++),city:extra.city||'Lahore',area:extra.area||'',role,blood_group:extra.blood_group||null,age:extra.age||null,availability:role==='donor',verified:role==='donor'};
  const {error}=await admin.from('profiles').upsert(profile);if(error)throw error;
  return user.id;
}
const adminId=await ensureUser('admin@bloodbridge.demo','Blood Bridge Admin','requester',{city:'Lahore'});
let {error:adminRoleError}=await admin.from('profiles').update({role:'admin',verified:true}).eq('id',adminId);
if(adminRoleError)throw adminRoleError;
const donorIds=[];
for(let i=0;i<donors.length;i++){
 const [name,blood_group,city,area]=donors[i];
 donorIds.push(await ensureUser(`demo.donor${String(i+1).padStart(2,'0')}@bloodbridge.demo`,name,'donor',{blood_group,city,area,age:22+(i%15)}));
}
const requesterIds=[];
for(let i=0;i<requesters.length;i++){
 const [name,city,area]=requesters[i];
 requesterIds.push(await ensureUser(`demo.requester${String(i+1).padStart(2,'0')}@bloodbridge.demo`,name,'requester',{city,area}));
}
// Re-running the seeder replaces only demo requests/history for these demo requester/donor accounts.
await admin.from('blood_requests').delete().in('requester_id',requesterIds);
await admin.from('donation_history').delete().in('donor_id',donorIds);
await admin.from('notifications').delete().in('user_id',[adminId,...donorIds,...requesterIds]);
const requestRows=[
 {requester_id:requesterIds[0],blood_group:'O+',units:2,city:'Lahore',area:'Johar Town',hospital:'Demo City Hospital',needed_by:new Date(Date.now()+86400000).toISOString().slice(0,10),urgency:'Urgent',contact:'+92 300 1111111',note:'Fictional demonstration record',public_visible:true,status:'pending'},
 {requester_id:requesterIds[0],blood_group:'A+',units:1,city:'Lahore',area:'Gulberg',hospital:'Demo General Hospital',needed_by:new Date(Date.now()+2*86400000).toISOString().slice(0,10),urgency:'Normal',contact:'+92 300 1111111',note:'Fictional demonstration record',public_visible:true,status:'contacted'},
 {requester_id:requesterIds[1],blood_group:'B+',units:2,city:'Islamabad',area:'G-10',hospital:'Demo Capital Medical Centre',needed_by:new Date(Date.now()+86400000).toISOString().slice(0,10),urgency:'Critical',contact:'+92 300 2222222',note:'Fictional demonstration record',public_visible:true,status:'pending'},
 {requester_id:requesterIds[2],blood_group:'AB+',units:1,city:'Karachi',area:'Gulshan',hospital:'Demo Seaview Hospital',needed_by:new Date(Date.now()+3*86400000).toISOString().slice(0,10),urgency:'Normal',contact:'+92 300 3333333',note:'Fictional demonstration record',public_visible:false,status:'fulfilled'},
 {requester_id:requesterIds[3],blood_group:'O-',units:1,city:'Rawalpindi',area:'Bahria Town',hospital:'Demo Twin Cities Hospital',needed_by:new Date(Date.now()+2*86400000).toISOString().slice(0,10),urgency:'Urgent',contact:'+92 300 4444444',note:'Fictional demonstration record',public_visible:true,status:'cancelled'},
 {requester_id:requesterIds[2],blood_group:'A-',units:1,city:'Karachi',area:'PECHS',hospital:'Demo East Medical Centre',needed_by:new Date(Date.now()+4*86400000).toISOString().slice(0,10),urgency:'Normal',contact:'+92 300 3333333',note:'Fictional demonstration record',public_visible:false,status:'pending'}
];
const {data:createdRequests,error:requestError}=await admin.from('blood_requests').insert(requestRows).select();if(requestError)throw requestError;
const responseRows=[];
for(const r of createdRequests){const matching=donors.findIndex(d=>d[1]===r.blood_group&&d[2]===r.city);if(matching>=0)responseRows.push({request_id:r.id,donor_id:donorIds[matching]});}
if(responseRows.length){const {error}=await admin.from('request_responses').upsert(responseRows,{onConflict:'request_id,donor_id'});if(error)throw error;}
const donationRows=[{donor_id:donorIds[1],donation_date:new Date(Date.now()-120*86400000).toISOString().slice(0,10),facility:'Demo Community Blood Centre',note:'Fictional demo history'},{donor_id:donorIds[3],donation_date:new Date(Date.now()-210*86400000).toISOString().slice(0,10),facility:'Demo General Hospital',note:'Fictional demo history'},{donor_id:donorIds[10],donation_date:new Date(Date.now()-90*86400000).toISOString().slice(0,10),facility:'Demo Twin Cities Centre',note:'Fictional demo history'}];
const {error:donationError}=await admin.from('donation_history').insert(donationRows);if(donationError)throw donationError;
console.log('Demo data is ready. All records are fictional.');
console.log('Admin: admin@bloodbridge.demo / '+password);
console.log('Requester: demo.requester01@bloodbridge.demo / '+password);
console.log('Donor: demo.donor01@bloodbridge.demo / '+password);
console.log('Created/reused '+donorIds.length+' donors, '+requesterIds.length+' requesters and '+createdRequests.length+' requests.');
