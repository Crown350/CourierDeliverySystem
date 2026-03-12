-- Скрипт создания БД для MS SQL Server
-- Проект: CourierDeliverySystem

CREATE TABLE users (
    id INT IDENTITY(1,1) PRIMARY KEY,
    username NVARCHAR(50) NOT NULL UNIQUE,
    password NVARCHAR(255) NOT NULL,
    role NVARCHAR(20) NOT NULL, -- 'dispatcher', 'courier'
    full_name NVARCHAR(100),
    phone NVARCHAR(20),
    location NVARCHAR(100),
    balance DECIMAL(10, 2) DEFAULT 0,
    rating FLOAT DEFAULT 5.0,
    is_online BIT DEFAULT 0
);

CREATE TABLE orders (
    id INT IDENTITY(1,1) PRIMARY KEY,
    client_name NVARCHAR(100),
    address NVARCHAR(255),
    phone NVARCHAR(20),
    description NVARCHAR(MAX),
    status NVARCHAR(20) DEFAULT 'Новый', -- 'Новый', 'Назначен', 'В работе', 'Доставлен'
    priority NVARCHAR(20),
    price DECIMAL(10, 2),
    courier_id INT,
    created_at DATETIME DEFAULT GETDATE(),
    completed_at DATETIME,
    zone NVARCHAR(50),
    FOREIGN KEY (courier_id) REFERENCES users(id)
);

CREATE TABLE status_history (
    id INT IDENTITY(1,1) PRIMARY KEY,
    order_id INT,
    status NVARCHAR(20),
    changed_at DATETIME DEFAULT GETDATE(),
    changed_by NVARCHAR(100),
    FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE
);
