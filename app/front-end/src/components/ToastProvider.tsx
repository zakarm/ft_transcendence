'use client';

import React from 'react';
import { ToastContainer, TypeOptions } from 'react-toastify';
import { IoAlertCircle, IoCheckmarkCircle, IoClose, IoInformationCircle, IoWarning } from 'react-icons/io5';
import { isRightToLeft, t } from '@/lib/text';

const icons: Record<TypeOptions, React.ReactNode> = {
  success: <IoCheckmarkCircle />,
  error: <IoAlertCircle />,
  warning: <IoWarning />,
  info: <IoInformationCircle />,
  default: <IoInformationCircle />,
};

function ToastProvider({ children }: { children: React.ReactNode }) {
  return (
    <>
      <ToastContainer
        position={isRightToLeft() ? 'top-left' : 'top-right'}
        rtl={isRightToLeft()}
        autoClose={5000}
        limit={4}
        theme="dark"
        icon={({ type }) => icons[type]}
        closeButton={({ closeToast }) => (
          <button type="button" className="toast-close" aria-label={t('common.close')} onClick={closeToast}>
            <IoClose />
          </button>
        )}
      />
      {children}
    </>
  );
}

export default ToastProvider;
