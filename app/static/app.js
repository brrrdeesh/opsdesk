"use strict";
const $ = id => document.getElementById(id);
let token = sessionStorage.getItem("opsdesk-token"), user = null, registering = false, currentTicket = null, offset = 0, listSequence = 0;
const limit = 12;
let toastTimer;
function node(tag, text, cls) {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
}
function notify(message) {
  $("toast").textContent = message; $("toast").hidden = false;
  clearTimeout(toastTimer); toastTimer = setTimeout(() => $("toast").hidden = true, 3200);
}
function errorMessage(e) { return e.message || "Something went wrong."; }
async function api(path, method="GET", data) {
  const headers = {"Accept":"application/json"};
  if (token) headers.Authorization = "Bearer " + token;
  if (data !== undefined) headers["Content-Type"] = "application/json";
  const response = await fetch("/api" + path, {method,headers,body:data === undefined ? undefined : JSON.stringify(data)});
  const payload = await response.json();
  if (!response.ok) {
    if (response.status === 401 && user) signOut();
    const msg = Array.isArray(payload.detail) ? payload.detail.map(x=>x.msg).join("; ") : payload.detail;
    throw new Error(msg || "Request failed.");
  }
  return payload;
}
function signOut() {
  token = null; user = null; currentTicket = null; sessionStorage.removeItem("opsdesk-token");
  $("workspace").hidden=true; $("auth").hidden=false;
  for (const d of document.querySelectorAll("dialog[open]")) d.close();
}
function useAuth(result) {
  token=result.token; sessionStorage.setItem("opsdesk-token",token); user=result.user; showWorkspace();
}
function showWorkspace() {
  $("auth").hidden=true; $("workspace").hidden=false;
  $("userName").textContent=user.name; $("avatar").textContent=user.name.slice(0,1).toUpperCase();
  $("userRole").textContent=user.role==="admin"?"Administrator":"Team member";
  $("roleLabel").textContent=user.role==="admin"?"Administrator workspace":"Member workspace";
  $("welcomeText").textContent=user.role==="admin"?"Monitor and manage every request.":"Track requests you've created or been assigned.";
  refresh();
}
$("switchAuth").addEventListener("click",()=>{
  registering=!registering; $("authHeading").textContent=registering?"Create your account":"Welcome back";
  $("authText").textContent=registering?"Join the workspace as a team member.":"Sign in to your workspace.";
  $("nameField").hidden=!registering; $("name").required=registering;
  $("password").minLength=registering?10:1;
  $("password").autocomplete=registering?"new-password":"current-password";
  $("authSubmit").textContent=registering?"Create account":"Sign in";
  $("switchText").textContent=registering?"Already a member?":"New to OpsDesk?";
  $("switchAuth").textContent=registering?"Sign in":"Create an account";
  $("authError").textContent="";
});
$("loginForm").addEventListener("submit",async e=>{
  e.preventDefault(); $("authError").textContent=""; $("authSubmit").disabled=true;
  try{
    const body={email:$("email").value,password:$("password").value};
    if(registering)body.name=$("name").value;
    useAuth(await api(registering?"/auth/register":"/auth/login","POST",body));
    $("password").value="";
  }catch(err){$("authError").textContent=errorMessage(err)}finally{$("authSubmit").disabled=false}
});
$("logout").addEventListener("click",signOut);
async function refresh(){await Promise.all([loadSummary(),loadTickets()])}
async function loadSummary(){
  try{const summary=await api("/summary"); for(const k of ["total","open","in_progress","resolved"])$(k).textContent=summary[k]}
  catch(err){$("listError").textContent=errorMessage(err)}
}
function pill(text){return node("span",text,"pill "+text.toLowerCase().replaceAll(" ","-"))}
function date(value){return new Date(value).toLocaleDateString(undefined,{month:"short",day:"numeric"})}
async function loadTickets(){
  const sequence=++listSequence; $("listError").textContent="";
  const query=new URLSearchParams({limit,offset});
  const status=$("statusFilter").value,priority=$("priorityFilter").value,q=$("search").value.trim();
  if(status)query.set("status",status);if(priority)query.set("priority",priority);if(q)query.set("q",q);
  try{
    const result=await api("/tickets?"+query);
    if(sequence!==listSequence)return;
    if(offset && result.total<=offset){offset=Math.max(0,Math.floor((result.total-1)/limit)*limit);return loadTickets()}
    const rows=$("ticketRows");rows.replaceChildren();$("resultCount").textContent=result.total+" request"+(result.total===1?"":"s");
    if(!result.items.length){const tr=node("tr"),td=node("td","No matching requests.","empty");td.colSpan=5;tr.append(td);rows.append(tr)}
    for(const item of result.items){
      const tr=node("tr"),titleCell=node("td"),link=node("button",item.title,"ticket-link");link.type="button";link.addEventListener("click",()=>openTicket(item.id));
      titleCell.append(link,node("span",item.category+" · #"+item.id.slice(0,8),"ticket-subtitle"));tr.append(titleCell);
      for(const val of [item.priority,item.status]){const td=node("td");td.append(pill(val));tr.append(td)}
      tr.append(node("td",item.assignee_name||"Unassigned"),node("td",date(item.updated_at)));rows.append(tr);
    }
    $("pageInfo").textContent=result.total?("Showing "+(offset+1)+"–"+Math.min(offset+limit,result.total)+" of "+result.total):"0 requests";
    $("prev").disabled=offset===0;$("next").disabled=offset+limit>=result.total;
  }catch(err){if(sequence===listSequence)$("listError").textContent=errorMessage(err)}
}
function filterChanged(){offset=0;loadTickets()}
$("statusFilter").addEventListener("change",filterChanged);$("priorityFilter").addEventListener("change",filterChanged);
let debounce;$("search").addEventListener("input",()=>{clearTimeout(debounce);debounce=setTimeout(filterChanged,250)});
$("refresh").addEventListener("click",refresh);$("prev").addEventListener("click",()=>{offset=Math.max(0,offset-limit);loadTickets()});$("next").addEventListener("click",()=>{offset+=limit;loadTickets()});
document.querySelectorAll(".nav-link").forEach(btn=>btn.addEventListener("click",()=>{
  const selected=btn.dataset.filter;
  document.querySelectorAll(".nav-link").forEach(b=>b.classList.toggle("active",b===btn));
  $("statusFilter").value=selected==="urgent"?"":selected;$("priorityFilter").value=selected==="urgent"?"Urgent":"";
  $("listTitle").textContent=selected==="urgent"?"Urgent requests":selected?selected+" requests":"All requests";filterChanged();
}));
document.querySelectorAll("[data-close]").forEach(btn=>btn.addEventListener("click",()=>$ (btn.dataset.close).close()));
$("newTicket").addEventListener("click",()=>{$("createForm").reset();$("createError").textContent="";$("createDialog").showModal()});
$("createForm").addEventListener("submit",async e=>{
  e.preventDefault();const button=e.target.querySelector("[type=submit]");button.disabled=true;$("createError").textContent="";
  try{await api("/tickets","POST",{title:$("ticketTitle").value,description:$("ticketDescription").value,category:$("ticketCategory").value,priority:$("ticketPriority").value});$("createDialog").close();offset=0;await refresh();notify("Request created.")}
  catch(err){$("createError").textContent=errorMessage(err)}finally{button.disabled=false}
});
async function openTicket(id){
  try{
    const item=await api("/tickets/"+id);currentTicket=item.id;
    $("detailTitle").textContent=item.title;$("detailId").textContent="REQUEST #"+item.id.slice(0,8);
    $("detailMeta").replaceChildren(pill(item.priority),pill(item.status),node("span",item.category,"plain"),node("span","Reported by "+item.reporter_name,"plain"));
    $("detailDescription").textContent=item.description;$("detailError").textContent="";
    const canUpdate=user.role==="admin"||item.assignee_id===user.id;
    $("updateForm").hidden=!canUpdate;$("assigneeLabel").hidden=user.role!=="admin";$("detailStatus").value=item.status;
    if(user.role==="admin"){
      const users=await api("/users");const select=$("detailAssignee");select.replaceChildren(new Option("Unassigned",""));
      users.forEach(u=>select.add(new Option(u.name,u.id)));select.value=item.assignee_id||"";
    }
    $("comments").replaceChildren();
    if(!item.comments.length)$("comments").append(node("p","No comments yet."));
    for(const c of item.comments){const card=node("div",undefined,"comment");card.append(node("strong",c.author_name),node("small",date(c.created_at)),node("p",c.body));$("comments").append(card)}
    $("commentBody").value="";if(!$("detailDialog").open)$("detailDialog").showModal();
  }catch(e){notify(errorMessage(e))}
}
$("updateForm").addEventListener("submit",async e=>{
  e.preventDefault();const button=e.target.querySelector("[type=submit]");button.disabled=true;
  const data={status:$("detailStatus").value};if(user.role==="admin")data.assignee_id=$("detailAssignee").value||null;
  try{await api("/tickets/"+currentTicket,"PATCH",data);notify("Request updated.");await openTicket(currentTicket);await refresh()}
  catch(err){$("detailError").textContent=errorMessage(err)}finally{button.disabled=false}
});
$("commentForm").addEventListener("submit",async e=>{
  e.preventDefault();const button=e.target.querySelector("button");button.disabled=true;
  try{await api("/tickets/"+currentTicket+"/comments","POST",{body:$("commentBody").value});await openTicket(currentTicket);await refresh();notify("Comment posted.")}
  catch(err){$("detailError").textContent=errorMessage(err)}finally{button.disabled=false}
});
(async()=>{if(token){try{user=await api("/me");showWorkspace()}catch{signOut()}}})();
