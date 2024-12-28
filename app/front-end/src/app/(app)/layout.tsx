import AuthChecker from '@/components/authChecker';
import MainContainer from '@/components/mainContainer';
import { WebSocketProvider } from '@/components/webSocket';

/** Every signed-in page shares this frame, so it stays in place while the pages change inside it. */
export default function AppLayout({ children }: { children: React.ReactNode }) {
  return (
    <AuthChecker>
      <WebSocketProvider>
        <MainContainer>{children}</MainContainer>
      </WebSocketProvider>
    </AuthChecker>
  );
}
