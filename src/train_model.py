import os
import cv2
import numpy as np
import tensorflow as tf
from tensorflow.keras import layers, models, regularizers
from tensorflow.keras.preprocessing.image import ImageDataGenerator
from tensorflow.keras.callbacks import EarlyStopping, ReduceLROnPlateau
import matplotlib.pyplot as plt

def build_advanced_cnn(input_shape=(64, 64, 1), num_classes=2):
    """
    Building a professional, high-accuracy CNN model for driver state classification.
    Uses BatchNormalization and L2 Regularization to improve stability and prevent overfitting.
    """
    model = models.Sequential([
        # FIRST BLOCK: Initial Feature Extraction
        layers.Conv2D(32, (3, 3), padding='same', input_shape=input_shape, kernel_regularizer=regularizers.l2(0.001)),
        layers.BatchNormalization(),
        layers.Activation('relu'),
        layers.MaxPooling2D(pool_size=(2, 2)),
        layers.Dropout(0.2),

        # SECOND BLOCK: Mid-level Patterns
        layers.Conv2D(64, (3, 3), padding='same'),
        layers.BatchNormalization(),
        layers.Activation('relu'),
        layers.MaxPooling2D(pool_size=(2, 2)),
        layers.Dropout(0.3),

        # THIRD BLOCK: Complex Features
        layers.Conv2D(128, (3, 3), padding='same'),
        layers.BatchNormalization(),
        layers.Activation('relu'),
        layers.MaxPooling2D(pool_size=(2, 2)),
        layers.Dropout(0.4),

        # DENSE CLASSIFICATION
        layers.Flatten(),
        layers.Dense(256),
        layers.BatchNormalization(),
        layers.Activation('relu'),
        layers.Dropout(0.5),
        
        # OUTPUT: Probability distribution over classes
        layers.Dense(num_classes, activation='softmax')
    ])

    model.compile(optimizer=tf.keras.optimizers.Adam(learning_rate=0.001),
                  loss='sparse_categorical_crossentropy',
                  metrics=['accuracy'])
    
    return model

def train_specialized_model(data_dir, model_name="eye_state_cnn"):
    """
    Generalized training function for either Eye State or Yawn State.
    """
    IMG_SIZE = 64
    BATCH_SIZE = 32
    MODEL_SAVE_PATH = f"f:/ML/driver-alert-system/models/{model_name}.keras"

    # PREMIUM DATA AUGMENTATION
    train_datagen = ImageDataGenerator(
        rescale=1./255,
        rotation_range=15,
        width_shift_range=0.15,
        height_shift_range=0.15,
        shear_range=0.15,
        zoom_range=0.15,
        brightness_range=[0.8, 1.2],
        horizontal_flip=True,
        validation_split=0.2
    )

    train_gen = train_datagen.flow_from_directory(
        os.path.join(data_dir, 'train'),
        target_size=(IMG_SIZE, IMG_SIZE),
        batch_size=BATCH_SIZE,
        color_mode='grayscale',
        class_mode='sparse',
        subset='training'
    )

    val_gen = train_datagen.flow_from_directory(
        os.path.join(data_dir, 'train'),
        target_size=(IMG_SIZE, IMG_SIZE),
        batch_size=BATCH_SIZE,
        color_mode='grayscale',
        class_mode='sparse',
        subset='validation'
    )

    model = build_advanced_cnn()
    model.summary()

    # SMART CALLBACKS
    early_stop = EarlyStopping(monitor='val_loss', patience=5, restore_best_weights=True)
    lr_reduction = ReduceLROnPlateau(monitor='val_loss', factor=0.2, patience=3, min_lr=0.00001)

    history = model.fit(
        train_gen,
        epochs=50, # High epoch limit because early_stop will handle it
        validation_data=val_gen,
        callbacks=[early_stop, lr_reduction]
    )

    # Save and Plot
    if not os.path.exists('f:/ML/driver-alert-system/models'):
        os.makedirs('f:/ML/driver-alert-system/models')
        
    model.save(MODEL_SAVE_PATH)
    print(f"Professional Model saved to {MODEL_SAVE_PATH}")
    
    return history

if __name__ == "__main__":
    # To train Eye model: 
    # train_specialized_model('f:/ML/driver-alert-system/data', "eye_state_cnn")
    
    # To train Yawn model (ensure you have data/train/yawn and data/train/no_yawn):
    # train_specialized_model('f:/ML/driver-alert-system/data', "yawn_cnn")
    
    print("Advanced CNN Architecture Ready.")
