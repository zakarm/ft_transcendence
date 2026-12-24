import React, { FormEvent, ReactNode, useState } from 'react';
import Modal from 'react-bootstrap/Modal';
import { t } from '@/lib/text';

/** What the server asks for: a 2FA code, the password, or nothing when the account has neither. */
export type ProofKind = 'code' | 'password' | null;

export type Proof = Record<string, string>;

interface Props {
  kind: ProofKind;
  title?: string;
  button?: string;
  /* What is about to happen */
  children?: ReactNode;
  /* Has to be typed as well, before something that can't be undone */
  username?: string;
  /* Does the change. Resolves to false when the server refuses it. */
  onConfirm: (proof: Proof) => Promise<boolean>;
  onClose: () => void;
}

/* Asks for proof before a change that could take the account away from its owner */
export default function ConfirmIdentity({
  kind,
  title = t('confirm.title'),
  button = t('confirm.save'),
  children,
  username,
  onConfirm,
  onClose,
}: Props) {
  const [value, setValue] = useState('');
  const [typedName, setTypedName] = useState('');
  const [isBusy, setIsBusy] = useState(false);
  const withCode = kind === 'code';

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setIsBusy(true);
    const done = await onConfirm({
      ...(kind && { [withCode ? 'otp' : 'current_password']: value }),
      ...(username !== undefined && { username: typedName }),
    });
    setIsBusy(false);
    if (done) onClose();
    else setValue('');
  };

  return (
    <Modal show onHide={onClose} centered aria-labelledby="confirm-title">
      <Modal.Header closeButton closeVariant="white">
        <Modal.Title id="confirm-title" as="h2" className="panel-title">
          {title}
        </Modal.Title>
      </Modal.Header>
      <Modal.Body className="p-4">
        <form onSubmit={submit}>
          {children}
          {username !== undefined && (
            <div className="field mb-4">
              <label htmlFor="confirm-username">{t('confirm.username', { name: username })}</label>
              <input
                id="confirm-username"
                className="text-input"
                autoComplete="off"
                value={typedName}
                onChange={(e) => setTypedName(e.target.value)}
                autoFocus
                required
              />
            </div>
          )}
          {kind && (
            <div className="field mb-4">
              <label htmlFor="confirm-input">{t(withCode ? 'confirm.code' : 'confirm.password')}</label>
              <input
                key={kind}
                id="confirm-input"
                className="text-input"
                type={withCode ? 'text' : 'password'}
                inputMode={withCode ? 'numeric' : undefined}
                autoComplete={withCode ? 'one-time-code' : 'current-password'}
                maxLength={withCode ? 6 : 100}
                value={value}
                onChange={(e) => setValue(e.target.value)}
                autoFocus={username === undefined}
                required
              />
            </div>
          )}
          <button
            type="submit"
            className="button"
            disabled={isBusy || (username !== undefined && typedName !== username)}
          >
            {button}
          </button>
        </form>
      </Modal.Body>
    </Modal>
  );
}
