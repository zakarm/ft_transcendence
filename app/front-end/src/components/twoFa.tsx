import React, { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import Modal from 'react-bootstrap/Modal';
import QRCode from 'react-qr-code';
import OtpInput from 'react-otp-input';
import Cookies from 'js-cookie';
import { toast } from 'react-toastify';
import { serverUnreachable } from '@/utils/notify';
import showErrors from '@/utils/showErrors';
import { t } from '@/lib/text';

interface QrCode {
  value?: string;
  /* Proof that the password step of the sign-in succeeded. Not used while setting 2FA up. */
  token?: string;
  qr: boolean;
  setPassOTP?: (passed: boolean) => void;
}

export default function TwoFa({ value = '', token, qr, setPassOTP = () => {} }: QrCode) {
  const router = useRouter();
  const [otp, setOtp] = useState('');
  const [showModal, setShowModal] = useState(true);

  useEffect(() => {
    const fetchData = async () => {
      try {
        if (otp && otp.length === 6) {
          const csrftoken = Cookies.get('csrftoken') || '';
          const response = await fetch(`${process.env.NEXT_PUBLIC_BACKEND_HOST}/api/two-fa`, {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json',
              'X-CSRFToken': csrftoken,
              ...(qr && { Authorization: `Bearer ${Cookies.get('access')}` }),
            },
            body: JSON.stringify(qr ? { otp } : { two_fa_token: token, otp }),
          });

          if (response.ok) {
            if (!qr) {
              const data = await response.json();
              const { access, refresh } = data;
              toast.success(t('auth.welcomeDone'));
              Cookies.set('access', access);
              Cookies.set('refresh', refresh);
              router.push('/game');
            } else {
              setPassOTP(true);
              toast.success(t('auth.codeAccepted'));
              setShowModal(false);
            }
          } else {
            showErrors(await response.json());
            setOtp('');
          }
        }
      } catch (error) {
        serverUnreachable();
      }
    };

    fetchData();
  }, [otp]);

  const handleClose = () => {
    setShowModal(false);
    setPassOTP(false);
  };

  return (
    <Modal
      show={showModal}
      onHide={handleClose}
      centered
      backdrop="static"
      keyboard={qr}
      aria-labelledby="two-fa-title"
    >
      <Modal.Header closeButton={qr} closeVariant="white">
        <Modal.Title id="two-fa-title" as="h2" className="panel-title">
          {t('auth.twoFactor')}
        </Modal.Title>
      </Modal.Header>
      <Modal.Body className="p-4">
        {qr && (
          <>
            <p>{t('auth.scan')}</p>
            <div className="d-flex justify-content-center mb-4">
              <div className="bg-white p-3 rounded">
                <QRCode value={value} size={200} />
              </div>
            </div>
          </>
        )}
        <p>{t('auth.enterCode')}</p>
        <OtpInput
          value={otp}
          onChange={setOtp}
          numInputs={6}
          containerStyle={{ gap: 8, justifyContent: 'center' }}
          renderInput={(props, index) => (
            <input
              {...props}
              id={`otp-input-${index}`}
              className="text-input text-center px-0"
              inputMode="numeric"
              aria-label={t('auth.digit', { number: index + 1 })}
            />
          )}
          inputStyle={{ width: 46, height: 56, fontSize: '1.4rem', fontWeight: 700 }}
        />
      </Modal.Body>
    </Modal>
  );
}
