import React, { useEffect, useRef, useState } from "react";
import { AlertCircle, PanelLeft } from "lucide-react";
import { User } from "@/features/auth";
import { Session, SessionSelector, useSessions } from "@/features/sessions";
import { AddSourceDialog, LibraryPane, useDocuments } from "@/features/library";
import { ChatPane, Citation, useAsk } from "@/features/chat";
import { SourcePanel } from "@/features/sources";
import { UsagePanel } from "@/features/usage";
import { ProfilePanel } from "@/features/profile";
import { AskDocsOpenWidget, WidgetEmbedSheet } from "@/features/widget";
import { useTypewriter } from "@/shared/lib/useTypewriter";
import { FloatingSessionControls } from "./components/FloatingSessionControls";
import { DefaultScreen } from "./components/DefaultScreen";
import { CreateSessionDialog } from "./components/CreateSessionDialog";
import { DeleteSessionDialog } from "./components/DeleteSessionDialog";
import { RenameSessionDialog } from "./components/RenameSessionDialog";

const DEFAULT_DESCRIPTIONS: ReadonlyArray<string> = [
  "Upload documents to ask questions and receive verified answers with page citations.",
  "Your private research partner with strict data isolation.",
  "Ask questions across multiple PDFs and get instant answers with exact source references.",
  "Organize your documents and scraped websites into dedicated research sessions.",
];

export interface WorkspacePageProps {
  currentUser: User;
  onLogout: () => Promise<void>;
}

export const WorkspacePage: React.FC<WorkspacePageProps> = ({
  currentUser,
  onLogout,
}) => {
  const {
    sessions,
    activeSession,
    createSession,
    selectSession,
    renameSession,
    togglePinSession,
    deleteSession,
  } = useSessions();

  const {
    documents,
    uploading,
    scraping,
    uploadProgress,
    error: docError,
    upload,
    scrapeUrl,
    remove: removeDoc,
  } = useDocuments(activeSession?.id || null);

  const {
    messages,
    loading: askLoading,
    statusText,
    ask,
    editLastQuestion,
    switchQuestionVersion,
  } = useAsk(activeSession?.id || null);

  const pinnedCount = sessions.filter((s) => Boolean(s.is_pinned)).length;

  const [selectedDocIds, setSelectedDocIds] = useState<string[]>([]);
  const [activeCitation, setActiveCitation] = useState<Citation | null>(null);
  const [usageOpen, setUsageOpen] = useState<boolean>(false);
  const [profileOpen, setProfileOpen] = useState<boolean>(false);
  const [widgetSheetOpen, setWidgetSheetOpen] = useState<boolean>(false);
  const [liveWidgetToken, setLiveWidgetToken] = useState<string | null>(null);
  const [purging, setPurging] = useState<boolean>(false);
  const [sidebarOpen, setSidebarOpen] = useState<boolean>(() => {
    if (typeof window !== "undefined") {
      return window.innerWidth > 900;
    }
    return false;
  });
  const [newSessionTitle, setNewSessionTitle] = useState<string>("");
  const [creatingDefaultSession, setCreatingDefaultSession] =
    useState<boolean>(false);
  const [chatSearchQuery, setChatSearchQuery] = useState<string>("");
  const [docsOpen, setDocsOpen] = useState<boolean>(false);
  const [addSourceOpen, setAddSourceOpen] = useState<boolean>(false);
  const [sessionToDelete, setSessionToDelete] = useState<Session | null>(null);
  const [renameTitleValue, setRenameTitleValue] = useState<string>("");
  const [renamingSession, setRenamingSession] = useState<boolean>(false);

  const confirmDialogRef = useRef<HTMLDialogElement>(null);
  const createDialogRef = useRef<HTMLDialogElement>(null);
  const renameDialogRef = useRef<HTMLDialogElement>(null);

  const { displayedText: displayedDesc, advancePhrase } = useTypewriter(
    DEFAULT_DESCRIPTIONS,
    { typingSpeedMs: 18, autoLoopPauseMs: null, randomInitialIndex: true }
  );

  const handleGoHome = (): void => {
    selectSession(null);
    advancePhrase();
  };

  useEffect(() => {
    setSelectedDocIds([]);
    setChatSearchQuery("");
    setDocsOpen(false);
    setAddSourceOpen(false);
    setLiveWidgetToken(null);
  }, [activeSession?.id]);

  const handleToggleSelectDoc = (id: string): void => {
    setSelectedDocIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  const handleDeleteDoc = async (id: string): Promise<void> => {
    setSelectedDocIds((prev) => prev.filter((item) => item !== id));
    await removeDoc(id);
  };

  const handleSendQuery = async (query: string): Promise<void> => {
    try {
      await ask(query, selectedDocIds.length > 0 ? selectedDocIds : undefined);
    } catch {
      // Error message is presented directly within the chat message stream
    }
  };

  const handleEditLastQuestion = async (newText: string): Promise<void> => {
    try {
      await editLastQuestion(
        newText,
        selectedDocIds.length > 0 ? selectedDocIds : undefined
      );
    } catch {
      // Error message is presented directly within the chat message stream
    }
  };

  const handleConfirmEndSession = async (): Promise<void> => {
    const target = sessionToDelete || activeSession;
    if (!target || purging) return;
    setPurging(true);
    try {
      await deleteSession(target.id);
      confirmDialogRef.current?.close();
      setSessionToDelete(null);
    } finally {
      setPurging(false);
    }
  };

  const handleOpenRenameDialog = (): void => {
    if (!activeSession) return;
    setRenameTitleValue(activeSession.title);
    renameDialogRef.current?.showModal();
  };

  const handleRenameSubmit = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    if (!activeSession || renamingSession) return;
    const cleaned = renameTitleValue.trim();
    if (!cleaned || cleaned === activeSession.title) {
      renameDialogRef.current?.close();
      return;
    }
    setRenamingSession(true);
    try {
      await renameSession(activeSession.id, cleaned);
      renameDialogRef.current?.close();
    } finally {
      setRenamingSession(false);
    }
  };

  const handleDefaultCreate = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    const title = newSessionTitle.trim() || `Session ${sessions.length + 1}`;
    if (creatingDefaultSession) return;
    setCreatingDefaultSession(true);
    try {
      await createSession(title);
      setNewSessionTitle("");
      createDialogRef.current?.close();
      setSidebarOpen(false);
    } finally {
      setCreatingDefaultSession(false);
    }
  };

  return (
    <>
      {sidebarOpen && (
        <div
          className="sidebar-mobile-backdrop"
          onClick={() => setSidebarOpen(false)}
          aria-hidden="true"
        />
      )}
      <div className={`app-shell ${!sidebarOpen ? "app-shell--collapsed" : ""}`}>
        <SessionSelector
          sessions={sessions}
          activeSession={activeSession}
          currentUser={currentUser}
          collapsed={!sidebarOpen}
          onExpand={() => setSidebarOpen(true)}
          onToggleCollapse={() => setSidebarOpen((prev) => !prev)}
          onClose={() => setSidebarOpen(false)}
          onSelect={(session) => {
            if (session === null) {
              handleGoHome();
            } else {
              selectSession(session);
              if (typeof window !== "undefined" && window.innerWidth <= 900) {
                setSidebarOpen(false);
              }
            }
          }}
          onCreate={async (title) => {
            const s = await createSession(title);
            if (typeof window !== "undefined" && window.innerWidth <= 900) {
              setSidebarOpen(false);
            }
            return s;
          }}
          onDeleteSession={(s) => {
            setSessionToDelete(s);
            confirmDialogRef.current?.showModal();
          }}
          onOpenUsage={() => {
            setUsageOpen(true);
            if (typeof window !== "undefined" && window.innerWidth <= 900) {
              setSidebarOpen(false);
            }
          }}
          onOpenProfile={() => {
            setProfileOpen(true);
            if (typeof window !== "undefined" && window.innerWidth <= 900) {
              setSidebarOpen(false);
            }
          }}
        />

      <div className="workspace">
        {!sidebarOpen && (
          <button
            type="button"
            className="mobile-sidebar-floating-btn"
            onClick={() => setSidebarOpen(true)}
            title="Open sidebar"
            aria-label="Open sidebar"
          >
            <PanelLeft size={18} aria-hidden="true" />
          </button>
        )}

        {docError && (
          <div className="alert alert--danger" role="alert">
            <AlertCircle size={16} aria-hidden="true" />
            <span>{docError}</span>
          </div>
        )}

        {activeSession ? (
          <main
            className={`workspace__body ${
              docsOpen ? "workspace__body--docs-open" : ""
            }`}
          >
            <ChatPane
              messages={messages}
              loading={askLoading}
              statusText={statusText}
              onSend={handleSendQuery}
              onOpenAddSource={() => setAddSourceOpen(true)}
              onEditLastQuestion={handleEditLastQuestion}
              onSwitchQuestionVersion={switchQuestionVersion}
              onCitationClick={(cit) => setActiveCitation(cit)}
              disabled={false}
              selectedCount={selectedDocIds.length}
              totalDocsCount={documents.length}
              searchQuery={chatSearchQuery}
              onClearSearch={() => setChatSearchQuery("")}
              topRightControls={
                <FloatingSessionControls
                  activeSession={activeSession}
                  docsOpen={docsOpen}
                  documentsCount={documents.length}
                  onToggleDocs={() => setDocsOpen((prev) => !prev)}
                  pinnedCount={pinnedCount}
                  onTogglePinSession={togglePinSession}
                  onOpenRename={handleOpenRenameDialog}
                  onOpenDelete={() => {
                    setSessionToDelete(activeSession);
                    confirmDialogRef.current?.showModal();
                  }}
                  onOpenEmbedWidget={() => setWidgetSheetOpen(true)}
                  chatSearchQuery={chatSearchQuery}
                  onSearchQueryChange={setChatSearchQuery}
                />
              }
            />

            <div
              className={`workspace__library-container ${
                docsOpen ? "workspace__library-container--open" : ""
              }`}
            >
              {docsOpen && (
                <div
                  className="docs-drawer-backdrop"
                  onClick={() => setDocsOpen(false)}
                  aria-hidden="true"
                />
              )}
              <LibraryPane
                documents={documents}
                selectedIds={selectedDocIds}
                onToggleSelect={handleToggleSelectDoc}
                onClearSelection={() => setSelectedDocIds([])}
                uploading={uploading}
                scraping={scraping}
                uploadProgress={uploadProgress}
                onUpload={async (file) => {
                  await upload(file);
                }}
                onScrapeUrl={async (url) => {
                  await scrapeUrl(url);
                }}
                onDelete={handleDeleteDoc}
                onOpenWidgetModal={() => setWidgetSheetOpen(true)}
                onClose={() => setDocsOpen(false)}
              />
            </div>
          </main>
        ) : (
          <DefaultScreen
            displayedDescription={displayedDesc}
            sessions={sessions}
            onOpenCreateDialog={() => createDialogRef.current?.showModal()}
            onSelectSession={(s) => {
              selectSession(s);
              setSidebarOpen(false);
            }}
          />
        )}
      </div>

      <CreateSessionDialog
        dialogRef={createDialogRef}
        titleValue={newSessionTitle}
        onTitleChange={setNewSessionTitle}
        onSubmit={handleDefaultCreate}
        onCancel={() => {
          createDialogRef.current?.close();
          setNewSessionTitle("");
        }}
        creating={creatingDefaultSession}
      />

      <DeleteSessionDialog
        dialogRef={confirmDialogRef}
        sessionTitle={(sessionToDelete || activeSession)?.title}
        onConfirm={handleConfirmEndSession}
        onCancel={() => {
          confirmDialogRef.current?.close();
          setSessionToDelete(null);
        }}
        purging={purging}
      />

      <RenameSessionDialog
        dialogRef={renameDialogRef}
        titleValue={renameTitleValue}
        onTitleChange={setRenameTitleValue}
        onSubmit={handleRenameSubmit}
        onCancel={() => {
          renameDialogRef.current?.close();
          setRenameTitleValue(activeSession?.title || "");
        }}
        saving={renamingSession}
      />

      <SourcePanel
        citation={activeCitation}
        onClose={() => setActiveCitation(null)}
      />

      <AddSourceDialog
        open={addSourceOpen}
        onClose={() => setAddSourceOpen(false)}
        uploading={uploading}
        scraping={scraping}
        uploadProgress={uploadProgress}
        error={docError}
        onUpload={async (file) => {
          await upload(file);
        }}
        onScrapeUrl={async (url) => {
          await scrapeUrl(url);
        }}
      />

      <UsagePanel
        open={usageOpen}
        isAdmin={currentUser.role === "admin"}
        onClose={() => setUsageOpen(false)}
      />

      <ProfilePanel
        open={profileOpen}
        currentUser={currentUser}
        onClose={() => setProfileOpen(false)}
        onLogout={onLogout}
      />

      <WidgetEmbedSheet
        open={widgetSheetOpen}
        session={activeSession}
        onClose={() => setWidgetSheetOpen(false)}
        previewActive={Boolean(liveWidgetToken)}
        onToggleLivePreview={(token) => {
          setLiveWidgetToken((prev) => (prev ? null : token));
          setWidgetSheetOpen(false);
        }}
      />

      {liveWidgetToken && (
        <AskDocsOpenWidget
          widgetToken={liveWidgetToken}
          title={activeSession?.title || "Organization Knowledge Base"}
          onClosePreview={() => setLiveWidgetToken(null)}
        />
      )}
    </div>
    </>
  );
};
