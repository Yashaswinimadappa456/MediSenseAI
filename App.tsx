import { useEffect, useMemo, useState } from 'react';
import { Check } from 'lucide-react';
import {
  onAuthStateChanged,
  signInWithPopup,
  signOut,
  type User,
} from 'firebase/auth';
import type {
  AppRoute,
  AppSettings,
  ChatMessage,
  LocalizedAnalysisContent,
  ReportRecord,
  SupportedLanguage,
} from './types';
import { TRANSLATIONS } from './i18n/translations';
import { auth, googleProvider } from './firebase';
import {
  deleteUserMessagesForReport,
  deleteUserReport,
  ensureUserProfile,
  fetchUserMessages,
  fetchUserReports,
  saveUserMessage,
  saveUserReport,
  updateUserPreferences,
  updateUserReportTranslation,
} from './services/firestoreService';
import { LandingPage } from './components/LandingPage';
import { DashboardShell } from './components/DashboardShell';
import { OverviewView } from './components/OverviewView';
import { AnalyzeReportView } from './components/AnalyzeReportView';
import { ChatView } from './components/ChatView';
import { MyReportsView } from './components/MyReportsView';
import { OrganExplorer } from './components/OrganExplorer';
import { SettingsView } from './components/SettingsView';

const STORAGE_KEYS = {
  uploadedReports: 'medisense_uploaded_reports_v1',
  messages: 'medisense_chat_messages_v1',
  settings: 'medisense_settings_v1',
};

const DEFAULT_SETTINGS: AppSettings = {
  defaultLanguage: 'en',
  simplifyReadingLevel: 'everyday',
  includeTermOrigin: true,
  autoSaveReports: true,
};

function readStorage<T>(key: string, fallback: T): T {
  try {
    const raw = window.localStorage.getItem(key);
    if (!raw) return fallback;
    return JSON.parse(raw) as T;
  } catch {
    return fallback;
  }
}

export default function App() {
  const [route, setRoute] = useState<AppRoute>('landing');
  const [user, setUser] = useState<User | null>(null);
  const [authReady, setAuthReady] = useState(false);
  const [authLoading, setAuthLoading] = useState(false);

  const [uploadedReports, setUploadedReports] = useState<ReportRecord[]>(() =>
    readStorage<ReportRecord[]>(STORAGE_KEYS.uploadedReports, []).filter((r) => !r.isDemo)
  );
  const [messages, setMessages] = useState<ChatMessage[]>(() =>
    readStorage<ChatMessage[]>(STORAGE_KEYS.messages, [])
  );
  const [settings, setSettings] = useState<AppSettings>(() =>
    readStorage<AppSettings>(STORAGE_KEYS.settings, DEFAULT_SETTINGS)
  );
  const [activeReportId, setActiveReportId] = useState<string | null>(null);
  const [reportLanguageMap, setReportLanguageMap] = useState<Record<string, SupportedLanguage>>({});
  const [chatReportId, setChatReportId] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const uiLanguage = settings.defaultLanguage;
  const t = TRANSLATIONS[uiLanguage];

  // Keep <html lang="..."> synced for crisp Kannada font shaping and screen readers
  useEffect(() => {
    document.documentElement.lang = uiLanguage;
  }, [uiLanguage]);

  // Listen to Firebase Auth state and hydrate user profile, reports, and chat history
  useEffect(() => {
    const unsubscribe = onAuthStateChanged(auth, async (currentUser) => {
      setUser(currentUser);
      setAuthReady(true);

      if (!currentUser) return;

      try {
        const profile = await ensureUserProfile(currentUser, settings);
        setSettings((prev) => ({
          ...prev,
          defaultLanguage: profile.defaultLanguage,
          simplifyReadingLevel: profile.simplifyReadingLevel,
          autoSaveReports: profile.autoSaveReports,
        }));

        const [remoteReports, remoteMessages] = await Promise.all([
          fetchUserReports(currentUser.uid),
          fetchUserMessages(currentUser.uid),
        ]);

        const realReports = remoteReports.filter((r) => !r.isDemo);
        setUploadedReports(realReports);
        setMessages(remoteMessages);
        if (realReports.length > 0) {
          setChatReportId(realReports[0].id);
        }
      } catch (err) {
        console.error('Failed to sync user data from Firestore:', err);
      }
    });
    return unsubscribe;
  }, []);

  const allReports = useMemo(
    () =>
      uploadedReports.map((r) => ({
        ...r,
        activeLanguage: reportLanguageMap[r.id] || r.activeLanguage,
      })),
    [uploadedReports, reportLanguageMap]
  );

  const activeReport = useMemo(
    () => allReports.find((r) => r.id === activeReportId) || null,
    [allReports, activeReportId]
  );

  // Guest-mode localStorage caching
  useEffect(() => {
    if (user || !settings.autoSaveReports) return;
    try {
      window.localStorage.setItem(
        STORAGE_KEYS.uploadedReports,
        JSON.stringify(uploadedReports)
      );
    } catch {
      // ignore storage quota
    }
  }, [uploadedReports, settings.autoSaveReports, user]);

  useEffect(() => {
    if (user) return;
    try {
      window.localStorage.setItem(STORAGE_KEYS.messages, JSON.stringify(messages.slice(-80)));
    } catch {
      // ignore storage quota
    }
  }, [messages, user]);

  useEffect(() => {
    try {
      window.localStorage.setItem(STORAGE_KEYS.settings, JSON.stringify(settings));
    } catch {
      // ignore storage quota
    }
  }, [settings]);

  const showToast = (text: string) => {
    setToast(text);
    window.setTimeout(() => {
      setToast((prev) => (prev === text ? null : prev));
    }, 2800);
  };

  const navigate = (nextRoute: AppRoute) => {
    setRoute(nextRoute);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const handleChangeLanguage = (nextLang: SupportedLanguage) => {
    const nextSettings: AppSettings = { ...settings, defaultLanguage: nextLang };
    setSettings(nextSettings);
    if (user) {
      void updateUserPreferences(user.uid, nextSettings).catch(() => {});
    }
  };

  const handleUpdateSettings = (nextSettings: AppSettings) => {
    setSettings(nextSettings);
    if (user) {
      void updateUserPreferences(user.uid, nextSettings).catch(() => {});
    }
    showToast(TRANSLATIONS[nextSettings.defaultLanguage].settings.toastSaved);
  };

  const handleSignIn = async () => {
    setAuthLoading(true);
    try {
      await signInWithPopup(auth, googleProvider);
      showToast(t.auth.signInSuccess);
    } catch {
      showToast(t.auth.authError);
    } finally {
      setAuthLoading(false);
    }
  };

  const handleSignOut = async () => {
    try {
      await signOut(auth);
      setUploadedReports(
        readStorage<ReportRecord[]>(STORAGE_KEYS.uploadedReports, []).filter((r) => !r.isDemo)
      );
      setMessages(readStorage<ChatMessage[]>(STORAGE_KEYS.messages, []));
      setActiveReportId(null);
      setChatReportId(null);
      showToast(t.auth.signOutSuccess);
    } catch {
      showToast(t.auth.authError);
    }
  };

  const handleOpenReport = (reportId: string, preferredLang?: SupportedLanguage) => {
    if (preferredLang) {
      setReportLanguageMap((prev) => ({ ...prev, [reportId]: preferredLang }));
    }
    setActiveReportId(reportId);
    setChatReportId(reportId);
    navigate('analyze');
  };

  const handleReportAnalyzed = (record: ReportRecord) => {
    setUploadedReports((prev) => [record, ...prev]);
    setReportLanguageMap((prev) => ({ ...prev, [record.id]: record.activeLanguage }));
    setActiveReportId(record.id);
    setChatReportId(record.id);

    if (user && authReady && settings.autoSaveReports) {
      void saveUserReport(user.uid, record).catch(() => {});
    }
  };

  const handleUpdateReportTranslation = (
    reportId: string,
    language: SupportedLanguage,
    content: LocalizedAnalysisContent
  ) => {
    setReportLanguageMap((prev) => ({ ...prev, [reportId]: language }));

    const existingReport = uploadedReports.find((r) => r.id === reportId);
    setUploadedReports((prev) =>
      prev.map((r) =>
        r.id === reportId
          ? {
              ...r,
              activeLanguage: language,
              translations: {
                ...r.translations,
                [language]: content,
              },
            }
          : r
      )
    );

    if (user && existingReport && settings.autoSaveReports) {
      void updateUserReportTranslation(user.uid, existingReport, language, content).catch(
        () => {}
      );
    }
  };

  const handleDeleteReport = (reportId: string) => {
    const remaining = uploadedReports.filter((r) => r.id !== reportId);
    setUploadedReports(remaining);
    setMessages((prev) => prev.filter((m) => m.reportId !== reportId));
    if (activeReportId === reportId) setActiveReportId(null);
    if (chatReportId === reportId) setChatReportId(remaining[0]?.id || null);

    if (user) {
      void Promise.all([
        deleteUserReport(user.uid, reportId),
        deleteUserMessagesForReport(user.uid, reportId),
      ]).catch(() => {});
    }
    showToast(t.reports.toastDeleted);
  };

  const handleAddMessage = (msg: ChatMessage) => {
    setMessages((prev) => [...prev, msg]);
    if (user && authReady) {
      void saveUserMessage(user.uid, msg).catch(() => {});
    }
  };

  const handleClearMessages = () => {
    if (chatReportId) {
      setMessages((prev) => prev.filter((m) => m.reportId !== chatReportId));
    } else {
      setMessages([]);
    }
    if (user) {
      void deleteUserMessagesForReport(user.uid, chatReportId).catch(() => {});
    }
  };

  const handleClearAllChats = () => {
    setMessages([]);
    if (user) {
      void deleteUserMessagesForReport(user.uid, null).catch(() => {});
    }
    showToast(t.settings.toastChatsCleared);
  };

  const handleResetUploaded = () => {
    const toDelete = uploadedReports.map((r) => r.id);
    setUploadedReports([]);
    setActiveReportId(null);
    setChatReportId(null);
    window.localStorage.removeItem(STORAGE_KEYS.uploadedReports);
    if (user && toDelete.length > 0) {
      void Promise.all(toDelete.map((id) => deleteUserReport(user.uid, id))).catch(() => {});
    }
    showToast(t.settings.toastReportsCleared);
  };

  const toastNode = toast && (
    <div
      role="status"
      aria-live="polite"
      className="fixed bottom-5 right-5 z-50 flex items-center gap-2.5 px-4 py-2.5 rounded-2xl glass-panel-cyan text-[#EAF8FF] text-[13.5px] font-medium shadow-xl animate-fade-slide-up"
    >
      <Check className="w-4 h-4 text-[#14E2C8] shrink-0" />
      <span>{toast}</span>
    </div>
  );

  if (route === 'landing') {
    return (
      <>
        <LandingPage
          uiLanguage={uiLanguage}
          onChangeLanguage={handleChangeLanguage}
          onGetStarted={() => navigate('overview')}
          onAnalyzeReport={() => {
            setActiveReportId(null);
            navigate('analyze');
          }}
        />
        {toastNode}
      </>
    );
  }

  return (
    <DashboardShell
      activeRoute={route}
      onNavigate={navigate}
      reportsCount={allReports.length}
      uiLanguage={uiLanguage}
      onChangeLanguage={handleChangeLanguage}
      user={user}
      authLoading={authLoading}
      onSignIn={handleSignIn}
      onSignOut={handleSignOut}
    >
      {route === 'overview' && (
        <OverviewView
          reports={allReports}
          uiLanguage={uiLanguage}
          onNavigate={(next) => {
            if (next === 'analyze') setActiveReportId(null);
            navigate(next);
          }}
          onOpenReport={handleOpenReport}
          onChangeLanguage={handleChangeLanguage}
        />
      )}

      {route === 'analyze' && (
        <AnalyzeReportView
          activeReport={activeReport}
          settings={settings}
          uiLanguage={uiLanguage}
          onReportAnalyzed={handleReportAnalyzed}
          onUpdateReportTranslation={handleUpdateReportTranslation}
          onClearActiveReport={() => setActiveReportId(null)}
          onOpenChat={(reportId) => {
            setChatReportId(reportId);
            navigate('chat');
          }}
          onNotify={showToast}
        />
      )}

      {route === 'chat' && (
        <ChatView
          reports={allReports}
          selectedReportId={chatReportId}
          onSelectReport={setChatReportId}
          messages={messages}
          onAddMessage={handleAddMessage}
          onClearMessages={handleClearMessages}
          uiLanguage={uiLanguage}
          onNavigateAnalyze={() => {
            setActiveReportId(null);
            navigate('analyze');
          }}
          onNotify={showToast}
        />
      )}

      {route === 'reports' && (
        <MyReportsView
          reports={allReports}
          uiLanguage={uiLanguage}
          onOpenReport={handleOpenReport}
          onChatReport={(id) => {
            setChatReportId(id);
            navigate('chat');
          }}
          onDeleteReport={handleDeleteReport}
          onNavigateAnalyze={() => {
            setActiveReportId(null);
            navigate('analyze');
          }}
        />
      )}

      {route === 'explorer' && (
        <div className="animate-fade-slide-up">
          <OrganExplorer uiLanguage={uiLanguage} compact />
        </div>
      )}

      {route === 'settings' && (
        <SettingsView
          settings={settings}
          uiLanguage={uiLanguage}
          user={user}
          authLoading={authLoading}
          onSignIn={handleSignIn}
          onSignOut={handleSignOut}
          onUpdateSettings={handleUpdateSettings}
          onClearChats={handleClearAllChats}
          onResetWorkspace={handleResetUploaded}
          uploadedCount={uploadedReports.length}
        />
      )}

      {toastNode}
    </DashboardShell>
  );
}
