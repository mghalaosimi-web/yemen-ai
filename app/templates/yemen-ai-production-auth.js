function renderAuthView(view) {
        const isAr = state.lang === 'ar';
        if (view === 'account' && state.user) {
          el.authModalTitle.textContent = isAr ? 'حسابك في Yemen AI' : 'Your Yemen AI Account';
          el.authModalBody.innerHTML =
            '<div style="padding:12px;border-radius:12px;background:var(--surface);border:1px solid var(--border);">' +
              '<div style="font-weight:700;">' + escHtml(state.user.name || state.user.username || '') + '</div>' +
              '<div style="font-size:12.5px;color:var(--muted);">' + escHtml(state.user.role || 'user') + '</div>' +
            '</div>' +
            '<button id="logoutBtn" class="btn-danger" type="button" style="width:100%;margin-top:10px;">' + (isAr ? 'تسجيل الخروج' : 'Sign Out') + '</button>';
          $('logoutBtn').addEventListener('click', async function () {
            try { await fetch('/api/auth/logout', {method:'POST',credentials:'same-origin'}); }
            catch (e) { showToast(e.message); }
            state.user = null;
            renderUserFooter();
            el.authModal.classList.remove('open');
            if (location.pathname === '/login') location.href = '/assistant';
            else location.reload();
          });
          return;
        }

        if (view === 'google') {
          el.authModalTitle.textContent = isAr ? 'تسجيل الدخول بحساب Google' : 'Continue with Google';
          el.authModalBody.innerHTML =
            '<div style="display:flex;flex-direction:column;gap:8px;">' +
              '<a id="googleLoginBtn" class="google-btn" href="/api/auth/google/login?next=%2Fassistant">' +
                GOOGLE_G_SVG + '<span>' + (isAr ? 'المتابعة بحساب Google' : 'Continue with Google') + '</span>' +
              '</a>' +
              '<button id="backToSigninBtn" class="btn-secondary" type="button">' + (isAr ? 'رجوع' : 'Back') + '</button>' +
            '</div>';
          $('backToSigninBtn').addEventListener('click', function () { renderAuthView('signin'); });
          const googleBtn=$('googleLoginBtn');
          if(!googleAuthAvailable){
            googleBtn.setAttribute('aria-disabled','true');
            googleBtn.addEventListener('click',function(e){e.preventDefault();showToast(isAr?'تسجيل Google غير مهيأ في الخادم حالياً.':'Google sign-in is not configured on the server.');});
          }
          return;
        }

        if (view === 'otp' || view === 'emailTpl') {
          el.authModalTitle.textContent = isAr ? 'التحقق عبر البريد الإلكتروني' : 'Email verification';
          el.authModalBody.innerHTML =
            '<div style="padding:12px;border-radius:12px;background:var(--surface);border:1px solid var(--border);">' +
              '<p style="font-size:13px;color:var(--muted);margin:0;">' +
                (isAr ? 'رموز التحقق والبريد التجريبي غير متصلين بالخادم الحالي. لم يتم إنشاء رمز وهمي أو قبول تحقق غير حقيقي.' :
                'Email OTP is not connected to the current backend. No demo code is generated or accepted.') +
              '</p>' +
            '</div>' +
            '<button id="backToSigninBtn" class="btn-secondary" type="button">' + (isAr ? 'العودة لتسجيل الدخول' : 'Back to sign in') + '</button>';
          $('backToSigninBtn').addEventListener('click', function () { renderAuthView('signin'); });
          return;
        }

        const isReg = view === 'register';
        const isForgot = view === 'forgot';
        el.authModalTitle.textContent = isReg
          ? (isAr ? 'إنشاء حساب جديد' : 'Create Account')
          : isForgot
          ? (isAr ? 'استعادة كلمة المرور' : 'Reset Password')
          : (isAr ? 'تسجيل الدخول إلى Yemen AI' : 'Sign In to Yemen AI');

        el.authModalBody.innerHTML =
          '<form id="authForm" novalidate style="display:flex;flex-direction:column;gap:10px;">' +
            (!isForgot ? '<button id="googleModeBtn" class="google-btn" type="button">' + GOOGLE_G_SVG + '<span>' + (isAr ? 'المتابعة بحساب Google' : 'Continue with Google') + '</span></button>' : '') +
            (isReg ? '<div class="field-group"><label class="field-label" for="authName">' + (isAr ? 'اسم المستخدم' : 'Username') + '</label><input id="authName" class="field-input" type="text" autocomplete="username" minlength="3" maxlength="64" pattern="[A-Za-z0-9_.-]+" title="' + (isAr ? 'استخدم 3 إلى 64 حرفاً إنجليزياً أو رقماً أو _ أو . أو -' : 'Use 3–64 English letters, numbers, _, . or -') + '" required placeholder="username" /></div>' : '') +
            (!isReg && !isForgot ? '<div class="field-group"><label class="field-label" for="authEmail">' + (isAr ? 'اسم المستخدم' : 'Username') + '</label><input id="authEmail" class="field-input" type="text" autocomplete="username" required placeholder="username" /></div>' : '') +
            (isForgot ? '<div class="field-group"><label class="field-label" for="authEmail">' + (isAr ? 'البريد الإلكتروني' : 'Email') + '</label><input id="authEmail" class="field-input" type="email" autocomplete="email" /></div>' : '') +
            (!isForgot ? '<div class="field-group"><label class="field-label" for="authPass">' + (isAr ? 'كلمة المرور' : 'Password') + '</label><input id="authPass" class="field-input" type="password" autocomplete="' + (isReg ? 'new-password' : 'current-password') + '" minlength="' + (isReg ? '8' : '1') + '" maxlength="256" required /></div>' : '') +
            (isReg ? '<div class="field-group"><label class="field-label" for="authPassConfirm">' + (isAr ? 'تأكيد كلمة المرور' : 'Confirm password') + '</label><input id="authPassConfirm" class="field-input" type="password" autocomplete="new-password" minlength="8" maxlength="256" required /></div>' : '') +
            '<p id="authError" style="font-size:12px;color:var(--danger);margin:0;" role="alert"></p>' +
            '<button id="authSubmitBtn" class="btn-primary" type="submit" ' + (isForgot ? 'disabled title="غير متاح حالياً"' : '') + '>' +
              (isReg ? (isAr ? 'إنشاء حساب' : 'Create Account') : isForgot ? (isAr ? 'الاستعادة غير متاحة حالياً' : 'Recovery unavailable') : (isAr ? 'تسجيل الدخول' : 'Sign In')) +
            '</button>' +
            '<div style="display:flex;justify-content:space-between;font-size:12.5px;padding-top:4px;">' +
              '<button id="switchAuthModeBtn" type="button" style="color:var(--royal);font-weight:600;">' +
                (isReg ? (isAr ? 'لديك حساب؟ تسجيل الدخول' : 'Have an account? Sign In') : (isAr ? 'إنشاء حساب جديد' : 'Create account')) +
              '</button>' +
              (!isForgot ? '<button id="forgotPassBtn" type="button" style="color:var(--muted);">' + (isAr ? 'نسيت كلمة المرور؟ · غير متاح' : 'Forgot password? · Unavailable') + '</button>' : '') +
            '</div>' +
            '<button id="guestContinueBtn" class="btn-secondary" type="button">' + (isAr ? 'المتابعة كضيف' : 'Continue as Guest') + '</button>' +
          '</form>';

        const googleModeBtn=$('googleModeBtn');
        if(googleModeBtn && !googleAuthAvailable){
          googleModeBtn.disabled=true;
          googleModeBtn.setAttribute('aria-disabled','true');
          googleModeBtn.title=isAr?'تسجيل Google غير مهيأ على الخادم.':'Google sign-in is not configured on the server.';
        }
        if(googleModeBtn) googleModeBtn.addEventListener('click',function(){
          if(googleAuthAvailable) location.href='/api/auth/google/login?next=%2Fassistant';
        });
        $('switchAuthModeBtn').addEventListener('click', function () { renderAuthView(isReg ? 'signin' : 'register'); });
        const fBtn = $('forgotPassBtn');
        if (fBtn) {
          fBtn.disabled=true;
          fBtn.setAttribute('aria-disabled','true');
          fBtn.title=isAr?'استعادة كلمة المرور غير متاحة حالياً.':'Password recovery is not available yet.';
          fBtn.addEventListener('click', function () { renderAuthView('forgot'); });
        }
        $('guestContinueBtn').addEventListener('click', function () { el.authModal.classList.remove('open'); });
        $('authForm').addEventListener('submit', async function (event) {
          event.preventDefault();
          const rawUsername = ((isReg ? $('authName') : $('authEmail'))?.value || '').trim();
          const username = isReg ? rawUsername.toLowerCase() : rawUsername;
          const password = $('authPass')?.value || '';
          const error=$('authError'),button=$('authSubmitBtn');
          if(isForgot){error.textContent=isAr?'استعادة كلمة المرور غير مدعومة في API الحالي.':'Password recovery is not supported in the current API.';return;}
          if(button.disabled)return;
          if(!username || !password){error.textContent=isAr?'أدخل اسم المستخدم وكلمة المرور.':'Enter username and password.';(isReg ? $('authName') : $('authEmail'))?.focus();return;}
          if(isReg && !/^[A-Za-z0-9_.-]{3,64}$/.test(username)){error.textContent=isAr?'اسم المستخدم يجب أن يكون من 3 إلى 64 حرفاً، ويحتوي على أحرف إنجليزية أو أرقام أو _ أو . أو - فقط.':'Username must be 3–64 characters and use only English letters, numbers, _, . or -.';$('authName')?.focus();return;}
          if(isReg && password.length<8){error.textContent=isAr?'يجب أن تتكون كلمة المرور من 8 أحرف على الأقل.':'Password must contain at least 8 characters.';$('authPass')?.focus();return;}
          if(isReg && password!==$('authPassConfirm').value){error.textContent=isAr?'كلمتا المرور غير متطابقتين.':'Passwords do not match.';$('authPassConfirm')?.focus();return;}
          button.disabled=true;error.textContent=isReg ? (isAr?'جارٍ إنشاء الحساب...':'Creating account...') : (isAr?'جارٍ تسجيل الدخول...':'Signing in...');
          try{
            const response=await fetch(isReg?'/api/auth/register':'/api/auth/login',{
              method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},
              body:JSON.stringify({username,password})
            });
            const data=await response.json().catch(()=>({}));
            if(!response.ok){
              const detail=data.detail;
              const message=typeof detail==='string'?detail:(Array.isArray(detail)?detail.map(item=>item.msg||'').filter(Boolean).join(' · '):'');
              throw new Error(message || (isAr?'تعذر إتمام العملية. تحقق من البيانات وحاول مجدداً.':'Could not complete the request. Check your details and try again.'));
            }
            state.user={name:data.user?.username||username,username:data.user?.username||username,role:data.user?.role||'user'};
            renderUserFooter();el.authModal.classList.remove('open');
            const next=new URLSearchParams(location.search).get('next');
            const target=next && next.startsWith('/') && !next.startsWith('//') ? next : '/assistant';
            if(location.pathname==='/login')location.href=target;else location.reload();
          }catch(err){error.textContent=err.message;button.disabled=false;}
        });
      }