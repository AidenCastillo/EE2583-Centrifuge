// Copyright (c) 2026 Aiden Castillo, Quinton Casburn, Fielding Zogg, Ab Agboola. All Rights Reserved.
// Created for EE 2583 - Paul Morton - University of Texas at San Antonio.
// Unauthorized copying or submission of this file, via any medium, is strictly prohibited.
package org.ee2583.centrifuge;

import android.bluetooth.BluetoothAdapter;
import android.bluetooth.BluetoothDevice;
import android.bluetooth.BluetoothGatt;
import android.bluetooth.BluetoothGattCallback;
import android.bluetooth.BluetoothGattCharacteristic;
import android.bluetooth.BluetoothGattDescriptor;
import android.bluetooth.BluetoothManager;
import android.bluetooth.BluetoothProfile;
import android.bluetooth.le.BluetoothLeScanner;
import android.bluetooth.le.ScanCallback;
import android.bluetooth.le.ScanResult;
import android.bluetooth.le.ScanSettings;
import android.content.Context;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.os.ParcelUuid;
import android.util.Log;

import java.util.ArrayDeque;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Queue;
import java.util.Set;
import java.util.UUID;

public final class BluetoothController {
    public interface Listener {
        void onDeviceFound(String name, String address);
        void onConnected();
        void onData(byte[] data);
        void onError(String message);
    }

    private static final String TAG = "BleUart";
    private static final UUID SERVICE_UUID =
            UUID.fromString("0000ffe0-0000-1000-8000-00805f9b34fb");
    private static final UUID CHARACTERISTIC_UUID =
            UUID.fromString("0000ffe1-0000-1000-8000-00805f9b34fb");
    private static final UUID CCCD_UUID =
            UUID.fromString("00002902-0000-1000-8000-00805f9b34fb");
    private static final String TARGET_DEVICE_NAME = "CC41-A";
    private static final String TARGET_DEVICE_ADDRESS = "001583008A7F";

    private final Context context;
    private final Listener listener;
    private final BluetoothAdapter adapter;
    private BluetoothLeScanner scanner;
    private ScanCallback scanCallback;
    private BluetoothGatt gatt;
    private BluetoothGattCharacteristic characteristic;
    private boolean closed;
    private boolean targetFound;
    private final Set<String> loggedAdvertisements = new HashSet<>();
    private final Map<String, String> reportedNames = new HashMap<>();
    private final Queue<byte[]> writeQueue = new ArrayDeque<>();
    private final Handler mainHandler = new Handler(Looper.getMainLooper());
    private boolean writePending;
    private int writeRetryCount;

    public BluetoothController(Context context, Listener listener) {
        this.context = context;
        this.listener = listener;
        BluetoothManager manager =
                (BluetoothManager) context.getSystemService(Context.BLUETOOTH_SERVICE);
        this.adapter = manager == null ? null : manager.getAdapter();
    }

    public void startScan() {
        try {
            if (adapter == null || !adapter.isEnabled()) {
                fail("Bluetooth is unavailable or turned off");
                return;
            }
            scanner = adapter.getBluetoothLeScanner();
            if (scanner == null) {
                fail("Bluetooth LE scanning is unavailable");
                return;
            }
            closed = false;
            targetFound = false;
            loggedAdvertisements.clear();
            reportedNames.clear();
            scanCallback = new ScanCallback() {
                @Override
                public void onScanResult(int callbackType, ScanResult result) {
                    reportDevice(result);
                }

                @Override
                public void onBatchScanResults(java.util.List<ScanResult> results) {
                    for (ScanResult result : results) {
                        reportDevice(result);
                    }
                }

                @Override
                public void onScanFailed(int errorCode) {
                    fail("Bluetooth scan failed (" + errorCode + ")");
                }
            };
            ScanSettings settings = new ScanSettings.Builder()
                    .setScanMode(ScanSettings.SCAN_MODE_LOW_LATENCY)
                    .build();
            scanner.startScan(null, settings, scanCallback);
            Log.d(TAG, "BLE scan started");
        } catch (SecurityException error) {
            fail(error.getMessage());
        }
    }

    private synchronized void reportDevice(ScanResult result) {
        if (closed || gatt != null || targetFound) {
            return;
        }
        BluetoothDevice device = result.getDevice();
        String name = device.getName();
        android.bluetooth.le.ScanRecord record = result.getScanRecord();
        if ((name == null || name.isEmpty()) && record != null) {
            name = record.getDeviceName();
        }
        String address = device.getAddress();
        List<ParcelUuid> advertisedServices = record == null
                ? null : record.getServiceUuids();
        String advertisement = address + "|" + (name == null ? "" : name) + "|" + advertisedServices;
        if (loggedAdvertisements.add(advertisement)) {
            Log.d(TAG, "BLE device name=" + (name == null ? "<unnamed>" : name)
                    + " address=" + address + " rssi=" + result.getRssi()
                    + " services=" + advertisedServices);
        }
        String normalizedAddress = address == null
                ? "" : address.replace(":", "").replace("-", "").toUpperCase();
        boolean isTarget = (name != null
                && name.toUpperCase().contains(TARGET_DEVICE_NAME))
                || TARGET_DEVICE_ADDRESS.equals(normalizedAddress);
        if (isTarget) {
            targetFound = true;
            stopScan();
            if (!closed) {
                listener.onDeviceFound(name == null ? TARGET_DEVICE_NAME : name, address);
            }
            return;
        }
        String oldName = reportedNames.get(address);
        String reportedName = name == null ? "" : name;
        if (!reportedNames.containsKey(address) || !reportedName.equals(oldName)) {
            reportedNames.put(address, reportedName);
            listener.onDeviceFound(reportedName, address);
        }
    }

    public void connect(String address) {
        try {
            stopScan();
            BluetoothDevice device = adapter.getRemoteDevice(address);
            Log.d(TAG, "Connecting to selected BLE device " + address);
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
                gatt = device.connectGatt(context, false, gattCallback,
                        BluetoothDevice.TRANSPORT_LE);
            } else {
                gatt = device.connectGatt(context, false, gattCallback);
            }
            if (gatt == null) {
                fail("Could not start Bluetooth connection");
            }
        } catch (IllegalArgumentException error) {
            fail("Invalid Bluetooth address: " + address);
        } catch (SecurityException error) {
            fail(error.getMessage());
        }
    }

    private final BluetoothGattCallback gattCallback = new BluetoothGattCallback() {
        @Override
        public void onConnectionStateChange(BluetoothGatt currentGatt, int status, int newState) {
            Log.d(TAG, "GATT state=" + newState + " status=" + status);
            if (status != BluetoothGatt.GATT_SUCCESS) {
                fail("Bluetooth connection failed (" + status + ")");
            } else if (newState == BluetoothProfile.STATE_CONNECTED) {
                currentGatt.discoverServices();
            } else if (newState == BluetoothProfile.STATE_DISCONNECTED && !closed) {
                fail("Bluetooth device disconnected");
            }
        }

        @Override
        public void onServicesDiscovered(BluetoothGatt currentGatt, int status) {
            if (status != BluetoothGatt.GATT_SUCCESS) {
                fail("Bluetooth service discovery failed (" + status + ")");
                return;
            }
            android.bluetooth.BluetoothGattService service =
                    currentGatt.getService(SERVICE_UUID);
            characteristic = service == null ? null
                    : service.getCharacteristic(CHARACTERISTIC_UUID);
            if (characteristic == null) {
                fail("CC41-A UART characteristic was not found");
                return;
            }
            Log.d(TAG, "CC41 UART service and characteristic found");
            try {
                if (!currentGatt.setCharacteristicNotification(characteristic, true)) {
                    fail("Could not enable Bluetooth notifications");
                    return;
                }
                BluetoothGattDescriptor descriptor = characteristic.getDescriptor(CCCD_UUID);
                if (descriptor == null) {
                    listener.onConnected();
                } else {
                    descriptor.setValue(BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE);
                    if (!currentGatt.writeDescriptor(descriptor)) {
                        fail("Could not configure Bluetooth notifications");
                    }
                }
            } catch (SecurityException error) {
                fail(error.getMessage());
            }
        }

        @Override
        public void onDescriptorWrite(BluetoothGatt currentGatt,
                                      BluetoothGattDescriptor descriptor, int status) {
            if (status == BluetoothGatt.GATT_SUCCESS) {
                listener.onConnected();
            } else {
                fail("Bluetooth notification setup failed (" + status + ")");
            }
        }

        @Override
        public void onCharacteristicChanged(BluetoothGatt currentGatt,
                                            BluetoothGattCharacteristic changed) {
            listener.onData(changed.getValue());
        }

        @Override
        public void onCharacteristicChanged(BluetoothGatt currentGatt,
                                            BluetoothGattCharacteristic changed,
                                            byte[] value) {
            listener.onData(value);
        }

        @Override
        public void onCharacteristicWrite(BluetoothGatt currentGatt,
                                         BluetoothGattCharacteristic written, int status) {
            synchronized (BluetoothController.this) {
                if (status != BluetoothGatt.GATT_SUCCESS) {
                    fail("Bluetooth write failed (" + status + ")");
                    return;
                }
                if (!writeQueue.isEmpty()) {
                    writeQueue.remove();
                }
                writePending = false;
                writeRetryCount = 0;
                writeNext();
            }
        }
    };

    public void stopScan() {
        try {
            if (scanner != null && scanCallback != null) {
                scanner.stopScan(scanCallback);
            }
        } catch (SecurityException error) {
            fail(error.getMessage());
        }
        scanCallback = null;
    }

    public synchronized void write(byte[] data) {
        if (gatt == null || characteristic == null) {
            throw new IllegalStateException("Bluetooth is not connected");
        }
        writeQueue.add(data.clone());
        writeNext();
    }

    private synchronized void writeNext() {
        if (writePending || writeQueue.isEmpty() || closed) {
            return;
        }
        if (gatt == null || characteristic == null) {
            writeQueue.clear();
            throw new IllegalStateException("Bluetooth is not connected");
        }
        try {
            int writeType = (characteristic.getProperties()
                    & BluetoothGattCharacteristic.PROPERTY_WRITE_NO_RESPONSE) != 0
                    ? BluetoothGattCharacteristic.WRITE_TYPE_NO_RESPONSE
                    : BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT;
            characteristic.setWriteType(writeType);
            characteristic.setValue(writeQueue.peek());
            writePending = true;
            if (!gatt.writeCharacteristic(characteristic)) {
                writePending = false;
                if (writeRetryCount < 5) {
                    writeRetryCount++;
                    writePending = true;
                    mainHandler.postDelayed(() -> {
                        synchronized (BluetoothController.this) {
                            writePending = false;
                            writeNext();
                        }
                    }, 100);
                } else {
                    fail("Bluetooth write was not accepted after retries");
                }
            }
        } catch (SecurityException error) {
            writePending = false;
            fail(error.getMessage());
        }
    }

    public void close() {
        closed = true;
        stopScan();
        characteristic = null;
        if (gatt != null) {
            try {
                gatt.disconnect();
                gatt.close();
            } catch (SecurityException error) {
                listener.onError(error.getMessage());
            }
            gatt = null;
        }
        writeQueue.clear();
        writePending = false;
        writeRetryCount = 0;
    }

    private void fail(String message) {
        if (closed) {
            return;
        }
        closed = true;
        String errorMessage = message == null ? "Bluetooth operation failed" : message;
        Log.e(TAG, errorMessage);
        stopScan();
        if (gatt != null) {
            gatt.close();
            gatt = null;
        }
        characteristic = null;
        writeQueue.clear();
        writePending = false;
        writeRetryCount = 0;
        listener.onError(errorMessage);
    }
}
