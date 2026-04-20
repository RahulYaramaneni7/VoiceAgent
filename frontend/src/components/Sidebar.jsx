import React from 'react';
import { Link, useLocation } from 'react-router-dom';
import { 
  Home, Calendar, Mic, Users, Phone, Settings, LogOut, Zap 
} from 'lucide-react';
import './Sidebar.css';

function Sidebar() {
  const location = useLocation();
  
  const navItems = [
    { path: '/', label: 'Dashboard', icon: Home },
    { path: '/appointments', label: 'Appointments', icon: Calendar },
    { path: '/voice-call', label: 'Voice Call', icon: Mic },
    { path: '/doctors', label: 'Doctors', icon: Users },
    { path: '/call-logs', label: 'Call Logs', icon: Phone },
    { path: '/settings', label: 'Settings', icon: Settings },
  ];

  return (
    <aside className="sidebar">
      <div className="sidebar-header">
        <div className="logo">
          <Zap size={28} />
          <h1>VoiceAgent</h1>
        </div>
      </div>

      <nav className="nav-menu">
        {navItems.map((item) => {
          const Icon = item.icon;
          const isActive = location.pathname === item.path;
          
          return (
            <Link
              key={item.path}
              to={item.path}
              className={`nav-item ${isActive ? 'active' : ''}`}
            >
              <Icon size={20} />
              <span>{item.label}</span>
            </Link>
          );
        })}
      </nav>

      <div className="sidebar-footer">
        <button className="logout-btn">
          <LogOut size={20} />
          <span>Logout</span>
        </button>
      </div>
    </aside>
  );
}

export default Sidebar;
