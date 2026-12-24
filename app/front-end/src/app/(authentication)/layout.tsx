import WakeServer from '@/components/WakeServer';

export default function AuthenticationLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
      <WakeServer />
      {children}
    </>
  );
}
