async function loadInvoices(){const q=document.querySelector('#q')?.value||'',s=document.querySelector('#pay')?.value||'',from=document.querySelector('#dateFrom')?.value||'',to=document.querySelector('#dateTo')?.value||'';const r=await fetch(`/api/invoices?q=${encodeURIComponent(q)}&status=${s}&date_from=${encodeURIComponent(from)}&date_to=${encodeURIComponent(to)}&limit=100`);const d=await r.json();document.querySelector('#invoiceRows').innerHTML=d.items.map(x=>`<tr><td>${x.issue_date||'—'}</td><td><b>${esc(x.seller_name||'Chưa xác định')}</b></td><td>${esc(x.seller_tax_id||'—')}</td><td>${esc(x.invoice_symbol||'—')} / ${esc(x.invoice_number||'—')}</td><td class="num">${fmt(x.grand_total)} đ</td><td>${esc(x.payment_status)}</td><td>${esc(x.working_status)}</td><td><button class="tiny" onclick="packageInvoice(${x.id})">Đóng gói</button></td></tr>`).join('');document.querySelector('#count').textContent=`Tìm thấy ${d.total} hóa đơn · hiển thị ${d.items.length}`}
function esc(s){return String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}function fmt(n){return Number(n||0).toLocaleString('vi-VN')}
async function uploadZip(){const f=document.querySelector('#zipfile').files[0];if(!f)return alert('Chọn file ZIP trước');const fd=new FormData();fd.append('file',f);const el=document.querySelector('#zipresult');el.textContent='Đang xử lý ZIP…';const r=await fetch('/api/import/zip',{method:'POST',body:fd});const d=await r.json();el.textContent=r.ok?`Đã nhập ${d.items.length} XML. Đã lưu bản ZIP gốc và hồ sơ Working.`:(d.detail||'Có lỗi');loadInvoices()}
async function uploadPayments(){const f=document.querySelector('#payfile').files[0];if(!f)return alert('Chọn file Excel/CSV trước');const fd=new FormData();fd.append('file',f);const el=document.querySelector('#payresult');el.textContent='Đang nhập và đối chiếu…';const r=await fetch('/api/import/payments',{method:'POST',body:fd});const d=await r.json();el.textContent=r.ok?`Đã nhập ${d.imported} dòng thanh toán.`:(d.detail||'Có lỗi');loadInvoices()}
async function packageInvoice(id){if(!confirm('Tạo bản đóng gói mới? Bản gốc không bị xóa hoặc di chuyển.'))return;const r=await fetch(`/api/invoices/${id}/package`,{method:'POST'});const d=await r.json();alert(r.ok?`Đã tạo: ${d.path}`:(d.detail||'Không thể đóng gói'));loadInvoices()}

async function attachPdf(id,kind){const f=document.createElement('input');f.type='file';f.accept='.pdf';f.onchange=async()=>{if(!f.files[0])return;const fd=new FormData();fd.append('file',f.files[0]);const r=await fetch(`/api/invoices/${id}/attach/${kind}`,{method:'POST',body:fd});const d=await r.json();alert(r.ok?'Đã đính kèm PDF':(d.detail||'Có lỗi'));loadInvoices()};f.click()}

async function checkPortal(){const status=document.querySelector('#portalStatus'),message=document.querySelector('#portalMessage');try{const r=await fetch('/api/portal/status');const d=await r.json();status.textContent=d.open?'Đang mở · '+(d.url||''):'Chưa mở trình duyệt';message.textContent=d.open?'Phiên trình duyệt đang hoạt động. Hoàn tất đăng nhập/CAPTCHA trong cửa sổ cổng Thuế.':'Chưa có phiên trình duyệt.'}catch(e){message.textContent='Không kiểm tra được phiên: '+e}}
async function openPortal(){const message=document.querySelector('#portalMessage');const button=document.querySelector('#portal button[onclick="openPortal()"]');if(button){button.disabled=true;button.textContent='Đang kết nối…'}message.textContent='Đang mở cổng Thuế và kiểm tra biểu mẫu đăng nhập…';try{const r=await fetch('/api/portal/open',{method:'POST'});const d=await r.json();if(!r.ok)throw new Error(d.detail||'Không mở được trình duyệt');document.querySelector('#portalStatus').textContent=d.login_form?'Đã mở biểu mẫu đăng nhập':'Phiên trình duyệt đang hoạt động';message.textContent=d.message||'Đã kết nối cổng Thuế.'}catch(e){message.textContent='Không kết nối được cổng Thuế: '+String(e)}finally{if(button){button.disabled=false;button.textContent='Kết nối cổng Thuế'}}}
async function closePortal(){const r=await fetch('/api/portal/close',{method:'POST'});const d=await r.json();document.querySelector('#portalStatus').textContent='Đã đóng trình duyệt';document.querySelector('#portalMessage').textContent='Đã đóng cửa sổ; hồ sơ phiên đăng nhập cục bộ được giữ lại.'}

async function navigateIncoming(){
 const el=document.querySelector('#portalMessage');
 el.textContent='Đang mở mục Tra cứu hóa đơn bằng menu chính thức…';
 try{
  const r=await fetch('/api/portal/navigate-incoming',{method:'POST'});
  const d=await r.json();
  if(!r.ok)throw new Error(d.detail||'Không mở được mục tra cứu');
  el.textContent=d.message||'Đã xử lý điều hướng.';
  if(d.ok)await inspectPortal();
 }catch(e){el.textContent='Không điều hướng được: '+String(e)}
}
async function inspectPortal(){
 const el=document.querySelector('#portalMessage'),out=document.querySelector('#portalInspect');
 el.textContent='Đang phân tích DOM của tab cổng Thuế hiện tại (chỉ đọc)…';
 try{
  const r=await fetch('/api/portal/inspect');const d=await r.json();
  if(!r.ok)throw new Error(d.detail||'Không đọc được trang');
  if(!d.open){el.textContent=d.message||'Chưa mở trình duyệt';return}
  const s=d.structure||{};out.textContent=JSON.stringify(s,null,2);
  el.textContent='Phân tích xong: '+(s.title||'')+' · trạng thái '+(s.authState||'UNKNOWN')+' · '+(s.inputs||[]).length+' trường · '+(s.buttons||[]).length+' nút · '+(s.tabs||[]).length+' tab · '+(s.tables||[]).length+' bảng. Chỉ đọc cấu trúc giao diện; không bấm tìm kiếm, không gửi biểu mẫu, không tải hóa đơn.';
  out.parentElement.open=true;
 }catch(e){el.textContent='Lỗi phân tích: '+String(e)}
}
async function previewPortalResults(){const el=document.querySelector('#portalMessage');el.textContent='Đang đọc thử bảng hóa đơn đang hiển thị…';try{const r=await fetch('/api/portal/preview-results');const d=await r.json();if(!r.ok)throw new Error(d.detail||'Không đọc được bảng');if(!d.open){el.textContent=d.message||'Chưa mở trình duyệt';return}document.querySelector('#portalInspect').textContent=JSON.stringify(d.preview,null,2);const tables=d.preview?.tables||[];el.textContent='Đã đọc cấu trúc '+tables.length+' bảng. Dòng mẫu chỉ dùng để nhận diện cột và phân trang; chưa tải hoặc lưu hóa đơn.'}catch(e){el.textContent=String(e)}}


async function searchIncoming(){
 const from=document.querySelector('#searchFrom')?.value||'',to=document.querySelector('#searchTo')?.value||'';
 const el=document.querySelector('#portalMessage');
 if(!from||!to){el.textContent='Vui lòng chọn đủ ngày bắt đầu và ngày kết thúc.';return}
 el.textContent='Đang điền ngày và tìm hóa đơn mua vào…';
 try{
  const params=new URLSearchParams({date_from:from,date_to:to});
  const r=await fetch('/api/portal/search-incoming?'+params,{method:'POST'});
  const d=await r.json();
  if(!r.ok)throw new Error(d.detail||'Không tra cứu được');
  el.textContent=d.message||(d.ok?'Đã gửi tìm kiếm.':'Không thể tìm kiếm: '+(d.reason||'UNKNOWN'));
 }catch(e){el.textContent='Lỗi tìm kiếm: '+String(e)}
}

function vnDate(daysAgo){return new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Ho_Chi_Minh'}).format(new Date(Date.now()-daysAgo*86400000))}
for(const id of ['#searchFrom','#searchTo']){const e=document.querySelector(id);if(e&&!e.value)e.value=vnDate(1)}

async function portalCall(url,method='GET'){const r=await fetch(url,{method});const d=await r.json();if(!r.ok)throw new Error(d.detail||'Lỗi kết nối cổng Thuế');return d}

async function autoSearch(){
 const el=document.querySelector('#portalMessage'),btn=document.querySelector('#autoBtn');
 if(!el||!btn)return;
 btn.disabled=true;
 try{
  el.textContent='Đang mở cổng Thuế…';
  await portalCall('/api/portal/open','POST');
  const deadline=Date.now()+5*60*1000;
  let ready=false;
  while(!ready&&Date.now()<deadline){
   const result=await portalCall('/api/portal/inspect');
   const s=result.structure;
   if(!result.open||!s)throw new Error('Cửa sổ cổng Thuế đã đóng hoặc không đọc được trạng thái.');
   if(s.url&&s.url.includes('/tra-cuu/'))ready=true;
   else if(s.authState==='LIKELY_AUTHENTICATED'){
    el.textContent='Đã nhận diện phiên đăng nhập. Đang mở mục Tra cứu hóa đơn…';
    const nav=await portalCall('/api/portal/navigate-incoming','POST');
    ready=!!nav.ok;
    if(!ready)el.textContent=nav.message||'Chưa mở được mục tra cứu; sẽ kiểm tra lại…';
   }else{
    el.textContent='Hãy đăng nhập và nhập CAPTCHA trong cửa sổ cổng Thuế. App sẽ tự làm tiếp.';
   }
   if(!ready)await new Promise(r=>setTimeout(r,3000));
  }
  if(!ready)throw new Error('Quá 5 phút chưa vào được trang tra cứu. Hãy kiểm tra cửa sổ cổng Thuế rồi bấm lại.');
  await new Promise(r=>setTimeout(r,1200));
  await searchIncoming();
 }catch(e){el.textContent='Tự động tra cứu chưa hoàn tất: '+(e.message||String(e))}
 finally{btn.disabled=false}
}

