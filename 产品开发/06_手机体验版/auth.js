/**
 * auth.js — 运动系统面板 认证与用户管理模块
 *
 * 职责：
 *   1. 加载 mock_dataset.json 中的模拟用户数据
 *   2. 登录/注册/登出（localStorage 持久化）
 *   3. 管理员账号管理
 *   4. 为所有页面提供当前用户上下文
 *
 * 使用方式：所有页面 <script src="auth.js"></script> 后，
 *   通过 Auth.currentUser 获取当前登录用户，
 *   通过 Auth.isAdmin 判断是否为管理员。
 */

const Auth = (function () {
  'use strict';

  // ========== 管理员账号（硬编码） ==========
  const ADMIN_CREDENTIALS = {
    username: 'admin',
    password: 'admin123',
  };

  const ADMIN_PROFILE = {
    id: 'admin-001',
    username: 'admin',
    nickname: '系统管理员',
    role: 'admin',
    avatar: '🛡️',
    created_at: '2025-01-01T00:00:00',
  };

  // ========== 内部状态 ==========
  let _users = [];           // 所有用户（mock + 注册的）
  let _sessions = [];        // 所有运动会话
  let _currentUser = null;   // 当前登录用户
  let _isAdmin = false;      // 是否为管理员登录
  let _loaded = false;       // 数据是否已加载

  // ========== localStorage keys ==========
  const STORAGE_KEY_USER = 'motion_panel_current_user';
  const STORAGE_KEY_ADMIN = 'motion_panel_is_admin';
  const STORAGE_KEY_REGISTERED = 'motion_panel_registered_users';
  const STORAGE_KEY_SESSIONS_EXTRA = 'motion_panel_extra_sessions';

  // ========== 数据加载 ==========
  async function loadMockData() {
    if (_loaded) return;
    try {
      const resp = await fetch('/mock_dataset.json');
      if (!resp.ok) throw new Error('HTTP ' + resp.status);
      const dataset = await resp.json();
      _users = dataset.users || [];
      _sessions = dataset.sessions || [];

      // 给所有模拟用户添加默认手机号和密码，方便手机号登录
      let mockPhoneCounter = 13800000000;
      for (const u of _users) {
        if (!u.phone) {
          u.phone = String(mockPhoneCounter++);
        }
        if (!u.password) {
          u.password = '123456';
        }
        if (!u.nickname) {
          u.nickname = (u.gender === 'female' ? '健身女神' : '健身达人') + '·' + u.age;
        }
        if (!u.avatar) {
          u.avatar = u.gender === 'female' ? '👩' : '👨';
        }
      }

      // 合并已注册的用户（localStorage 中保存的）
      const registered = loadRegisteredUsers();
      for (const ru of registered) {
        // 避免 ID 重复
        if (!_users.find(u => u.id === ru.id)) {
          _users.push(ru);
        }
      }

      // 合并额外会话
      const extraSessions = loadExtraSessions();
      _sessions = _sessions.concat(extraSessions);

      _loaded = true;
      console.log(`[Auth] 已加载 ${_users.length} 个用户, ${_sessions.length} 条会话`);
    } catch (err) {
      console.error('[Auth] 加载 mock 数据失败:', err);
      // 降级：只用 localStorage 中的数据
      _users = loadRegisteredUsers();
      _sessions = loadExtraSessions();
      _loaded = true;
    }
  }

  function loadRegisteredUsers() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY_REGISTERED);
      return raw ? JSON.parse(raw) : [];
    } catch { return []; }
  }

  function saveRegisteredUsers() {
    // 只保存非 mock 的用户（password 字段存在的）
    const registered = _users.filter(u => u._registered);
    localStorage.setItem(STORAGE_KEY_REGISTERED, JSON.stringify(registered));
  }

  function loadExtraSessions() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY_SESSIONS_EXTRA);
      return raw ? JSON.parse(raw) : [];
    } catch { return []; }
  }

  function saveExtraSessions() {
    // 只保存非 mock 的会话（_extra 标记的）
    const extras = _sessions.filter(s => s._extra);
    localStorage.setItem(STORAGE_KEY_SESSIONS_EXTRA, JSON.stringify(extras));
  }

  // ========== 认证操作 ==========

  /**
   * 以某个 mock 用户身份登录（演示用途）
   * @param {string} userId - 用户 ID
   */
  function loginAsMockUser(userId) {
    const user = _users.find(u => u.id === userId);
    if (!user) return { success: false, error: '用户不存在' };
    _currentUser = user;
    _isAdmin = false;
    saveSession();
    return { success: true, user };
  }

  /**
   * 管理员登录
   * @param {string} username
   * @param {string} password
   */
  function loginAsAdmin(username, password) {
    if (username === ADMIN_CREDENTIALS.username && password === ADMIN_CREDENTIALS.password) {
      _currentUser = ADMIN_PROFILE;
      _isAdmin = true;
      saveSession();
      return { success: true, user: ADMIN_PROFILE };
    }
    return { success: false, error: '账号或密码错误' };
  }

  /**
   * 注册新用户
   * @param {object} profile - { nickname, phone, password, gender, age, height_cm, weight_kg }
   */
  function register(profile) {
    // 检查手机号是否已注册
    if (_users.find(u => u._registered && u.phone === profile.phone)) {
      return { success: false, error: '该手机号已注册' };
    }

    const newUser = {
      id: 'reg_' + Date.now() + '_' + Math.random().toString(36).slice(2, 8),
      nickname: profile.nickname || '健身达人',
      phone: profile.phone || '',
      password: profile.password || '',
      gender: profile.gender || 'male',
      age: parseInt(profile.age) || 25,
      height_cm: parseFloat(profile.height_cm) || 170,
      weight_kg: parseFloat(profile.weight_kg) || 65,
      resting_hr: parseInt(profile.resting_hr) || 70,
      activity_level: profile.activity_level || 'moderate',
      bmr: null,   // 由引擎计算
      tdee: null,
      goal: {
        type: 'fat_loss',
        target_kg: 3.0,
        period_days: 60,
        total_target_kcal: 23000,
        daily_target_kcal: 383,
      },
      avatar: profile.gender === 'female' ? '👩' : '👨',
      _registered: true,
      created_at: new Date().toISOString(),
    };

    // 简单计算 BMR
    const s = newUser.gender === 'male' ? 5 : -161;
    newUser.bmr = Math.round(10 * newUser.weight_kg + 6.25 * newUser.height_cm - 5 * newUser.age + s);
    const mult = { sedentary: 1.2, light: 1.375, moderate: 1.55, high: 1.725, very_high: 1.9 };
    newUser.tdee = Math.round(newUser.bmr * (mult[newUser.activity_level] || 1.2));

    _users.push(newUser);
    saveRegisteredUsers();

    // 自动登录
    _currentUser = newUser;
    _isAdmin = false;
    saveSession();

    return { success: true, user: newUser };
  }

  /**
   * 手机号 + 密码登录
   */
  function loginByPhone(phone, password) {
    const user = _users.find(u => u.phone === phone && u.password === password);
    if (!user) return { success: false, error: '手机号或密码错误' };
    _currentUser = user;
    _isAdmin = false;
    saveSession();
    return { success: true, user };
  }

  /**
   * 登出
   */
  function logout() {
    _currentUser = null;
    _isAdmin = false;
    localStorage.removeItem(STORAGE_KEY_USER);
    localStorage.removeItem(STORAGE_KEY_ADMIN);
  }

  /**
   * 恢复会话（页面刷新后）
   */
  function restoreSession() {
    try {
      const savedUser = localStorage.getItem(STORAGE_KEY_USER);
      const savedAdmin = localStorage.getItem(STORAGE_KEY_ADMIN);
      if (savedAdmin === 'true' && savedUser) {
        _currentUser = JSON.parse(savedUser);
        _isAdmin = true;
        return true;
      }
      if (savedUser) {
        _currentUser = JSON.parse(savedUser);
        _isAdmin = false;
        return true;
      }
    } catch { /* ignore */ }
    return false;
  }

  function saveSession() {
    if (_currentUser) {
      localStorage.setItem(STORAGE_KEY_USER, JSON.stringify(_currentUser));
      localStorage.setItem(STORAGE_KEY_ADMIN, _isAdmin ? 'true' : 'false');
    }
  }

  /**
   * 更新当前用户信息（如修改身高体重等）
   */
  function updateCurrentUser(updates) {
    if (!_currentUser) return false;
    Object.assign(_currentUser, updates);
    // 同步到 _users 数组
    const idx = _users.findIndex(u => u.id === _currentUser.id);
    if (idx >= 0) {
      Object.assign(_users[idx], updates);
      if (_users[idx]._registered) saveRegisteredUsers();
    }
    saveSession();
    return true;
  }

  // ========== 管理员功能 ==========

  function getAllUsers() {
    return _users;
  }

  function getUserSessions(userId) {
    return _sessions.filter(s => s.user_id === userId);
  }

  function deleteUser(userId) {
    const user = _users.find(u => u.id === userId);
    if (!user) return false;
    if (user.id === 'admin-001') return false; // 不能删除管理员
    _users = _users.filter(u => u.id !== userId);
    _sessions = _sessions.filter(s => s.user_id !== userId);
    if (user._registered) saveRegisteredUsers();
    return true;
  }

  function getSystemStats() {
    const totalKcal = _sessions.reduce((sum, s) => sum + (s.total_kcal || 0), 0);
    const totalMinutes = _sessions.reduce((sum, s) => sum + (s.duration_minutes || 0), 0);
    const mockUsers = _users.filter(u => !u._registered).length;
    const registeredUsers = _users.filter(u => u._registered).length;

    // 运动类型统计
    const exerciseCounts = {};
    _sessions.forEach(s => {
      const name = s.exercise_name || '未知';
      exerciseCounts[name] = (exerciseCounts[name] || 0) + 1;
    });

    return {
      totalUsers: _users.length,
      mockUsers,
      registeredUsers,
      totalSessions: _sessions.length,
      totalKcal: Math.round(totalKcal),
      totalMinutes: Math.round(totalMinutes),
      totalHours: Math.round(totalMinutes / 60 * 10) / 10,
      exerciseCounts,
    };
  }

  // ========== 获取当前用户展示信息 ==========
  function getUserDisplayName() {
    if (!_currentUser) return null;
    if (_isAdmin) return _currentUser.nickname;
    return _currentUser.nickname || _currentUser.phone || `用户 ${_currentUser.id.slice(0, 8)}`;
  }

  function getUserAvatar() {
    if (!_currentUser) return '👤';
    if (_isAdmin) return '🛡️';
    return _currentUser.avatar || (_currentUser.gender === 'female' ? '👩' : '👨');
  }

  // ========== 初始化 ==========
  async function init() {
    await loadMockData();
    restoreSession();
    return {
      loaded: _loaded,
      isLoggedIn: !!_currentUser,
      isAdmin: _isAdmin,
      currentUser: _currentUser,
      userCount: _users.length,
    };
  }

  // ========== 公开 API ==========
  return {
    // 属性
    get currentUser() { return _currentUser; },
    get isAdmin() { return _isAdmin; },
    get users() { return _users; },
    get sessions() { return _sessions; },
    get loaded() { return _loaded; },

    // 认证方法
    init,
    loginAsMockUser,
    loginAsAdmin,
    loginByPhone,
    register,
    logout,
    restoreSession,

    // 用户操作
    updateCurrentUser,
    getUserDisplayName,
    getUserAvatar,
    getUserSessions,
    getAllUsers,
    getSystemStats,
    deleteUser,
  };
})();
