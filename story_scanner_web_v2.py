#!/usr/bin/env python3
"""
StoryScanner Web Interface — Interactive NBC Newsroom Pipeline
Web-based interface for querying and filtering NBC O&O stories in real-time.
"""

from flask import Flask, render_template_string, jsonify, request
from story_scanner import StoryScanner, STATIONS
import threading
import webbrowser
from datetime import datetime
import pytz
import os

app = Flask(__name__)

# Global scanner instance
scanner = None
all_stories = []
last_scan_time = None
scan_history = []  # List of {timestamp, stories, stats} dicts
MAX_HISTORY = 10  # Keep last 10 scans

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>StoryScanner - NBC O&O Dashboard</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet">
    <style>
        @keyframes fadeIn {
            from { opacity: 0; transform: translateY(10px); }
            to { opacity: 1; transform: translateY(0); }
        }

        @keyframes shimmer {
            0% { background-position: -1000px 0; }
            100% { background-position: 1000px 0; }
        }

        @keyframes pulse {
            0%, 100% { opacity: 1; }
            50% { opacity: 0.6; }
        }

        @keyframes spin {
            0% { transform: rotate(0deg); }
            100% { transform: rotate(360deg); }
        }

        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }

        body {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
            background: linear-gradient(135deg, #1e3a8a 0%, #3b82f6 50%, #60a5fa 100%);
            min-height: 100vh;
            padding: 12px;
            color: #1e293b;
            transition: all 0.3s ease;
        }

        body.dark-mode {
            background: linear-gradient(135deg, #0f172a 0%, #1e293b 50%, #334155 100%);
            color: #e2e8f0;
        }

        body.dark-mode .header,
        body.dark-mode .controls-panel,
        body.dark-mode .video-panel,
        body.dark-mode .results-section {
            background: rgba(15, 23, 42, 0.95);
            box-shadow: 0 4px 20px rgba(0, 0, 0, 0.4);
        }

        body.dark-mode h1 {
            background: linear-gradient(135deg, #60a5fa 0%, #93c5fd 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
        }

        body.dark-mode .subtitle,
        body.dark-mode .search-label,
        body.dark-mode .favorites-label {
            color: #94a3b8;
        }

        body.dark-mode .search-input,
        body.dark-mode .station-select,
        body.dark-mode .timeline-select {
            background: #1e293b;
            border-color: #334155;
            color: #e2e8f0;
        }

        body.dark-mode .badge {
            background: #1e293b;
            border-color: #334155;
            color: #94a3b8;
        }

        body.dark-mode .badge.active {
            background: linear-gradient(135deg, #2563eb 0%, #3b82f6 100%);
            color: white;
        }

        body.dark-mode .stats-mini {
            border-color: #334155;
        }

        body.dark-mode .stat-mini-number {
            color: #60a5fa;
        }

        body.dark-mode .favorites-section {
            border-color: #334155;
        }

        body.dark-mode .favorite-item {
            background: #1e293b;
            color: #94a3b8;
        }

        body.dark-mode .favorite-item:hover {
            background: #334155;
            color: #e2e8f0;
        }

        body.dark-mode .favorite-item.active {
            background: linear-gradient(135deg, #2563eb 0%, #3b82f6 100%);
            color: white;
        }

        body.dark-mode .results-title {
            color: #e2e8f0;
        }

        body.dark-mode table {
            color: #e2e8f0;
        }

        body.dark-mode th {
            background: linear-gradient(135deg, #1e40af 0%, #2563eb 100%);
        }

        body.dark-mode td {
            border-color: #334155;
        }

        body.dark-mode tr:hover {
            background: #1e293b;
        }

        body.dark-mode .station-cell {
            color: #60a5fa;
        }

        body.dark-mode .market {
            color: #94a3b8;
        }

        body.dark-mode .link-cell a {
            color: #60a5fa;
        }

        body.dark-mode .logo {
            background: linear-gradient(135deg, #60a5fa 0%, #93c5fd 100%);
            background-size: 200% 200%;
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
        }

        body.dark-mode .logo-subtitle {
            color: #94a3b8;
        }

        body.dark-mode .modal-content {
            background: #1e293b;
            color: #e2e8f0;
        }

        body.dark-mode .modal-header {
            color: #e2e8f0;
        }

        body.dark-mode .modal-input {
            background: #0f172a;
            border-color: #334155;
            color: #e2e8f0;
        }

        body.dark-mode .modal-btn-secondary {
            background: #334155;
            color: #e2e8f0;
        }

        body.dark-mode .loading,
        body.dark-mode .no-results {
            color: #94a3b8;
        }

        body.dark-mode .spinner {
            border-color: #334155;
            border-top-color: #3b82f6;
        }

        .container {
            max-width: 1800px;
            margin: 0 auto;
        }

        .header {
            background: rgba(255, 255, 255, 0.98);
            border-radius: 12px;
            padding: 16px 24px;
            margin-bottom: 12px;
            box-shadow: 0 4px 20px rgba(0, 0, 0, 0.1);
            display: flex;
            justify-content: space-between;
            align-items: center;
        }

        h1 {
            font-size: 24px;
            font-weight: 800;
            background: linear-gradient(135deg, #1e40af 0%, #3b82f6 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
            letter-spacing: -0.5px;
        }

        .subtitle {
            font-size: 12px;
            color: #64748b;
            font-weight: 500;
            margin-top: 2px;
        }

        .header-controls {
            display: flex;
            align-items: center;
            gap: 16px;
        }

        .zoom-control {
            display: flex;
            align-items: center;
            gap: 8px;
            padding: 6px 12px;
            background: rgba(59, 130, 246, 0.1);
            border-radius: 8px;
        }

        .zoom-label {
            font-size: 11px;
            font-weight: 600;
            color: #475569;
            white-space: nowrap;
        }

        body.dark-mode .zoom-label {
            color: #94a3b8;
        }

        .zoom-slider {
            width: 100px;
            height: 4px;
            -webkit-appearance: none;
            appearance: none;
            background: linear-gradient(90deg, #e2e8f0 0%, #3b82f6 100%);
            border-radius: 4px;
            outline: none;
            cursor: pointer;
        }

        .zoom-slider::-webkit-slider-thumb {
            -webkit-appearance: none;
            appearance: none;
            width: 16px;
            height: 16px;
            background: linear-gradient(135deg, #1e40af 0%, #3b82f6 100%);
            border-radius: 50%;
            cursor: pointer;
            box-shadow: 0 2px 6px rgba(59, 130, 246, 0.4);
            transition: all 0.2s;
        }

        .zoom-slider::-webkit-slider-thumb:hover {
            transform: scale(1.2);
            box-shadow: 0 4px 10px rgba(59, 130, 246, 0.5);
        }

        .zoom-slider::-moz-range-thumb {
            width: 16px;
            height: 16px;
            background: linear-gradient(135deg, #1e40af 0%, #3b82f6 100%);
            border-radius: 50%;
            cursor: pointer;
            border: none;
            box-shadow: 0 2px 6px rgba(59, 130, 246, 0.4);
            transition: all 0.2s;
        }

        .zoom-slider::-moz-range-thumb:hover {
            transform: scale(1.2);
            box-shadow: 0 4px 10px rgba(59, 130, 246, 0.5);
        }

        body.dark-mode .zoom-control {
            background: rgba(59, 130, 246, 0.15);
        }

        body.dark-mode .zoom-slider {
            background: linear-gradient(90deg, #334155 0%, #60a5fa 100%);
        }

        body.dark-mode .zoom-slider::-webkit-slider-thumb {
            background: linear-gradient(135deg, #60a5fa 0%, #93c5fd 100%);
        }

        body.dark-mode .zoom-slider::-moz-range-thumb {
            background: linear-gradient(135deg, #60a5fa 0%, #93c5fd 100%);
        }

        .dark-mode-toggle {
            background: linear-gradient(135deg, #1e40af 0%, #3b82f6 100%);
            color: white;
            border: none;
            padding: 8px 16px;
            border-radius: 8px;
            cursor: pointer;
            font-size: 13px;
            font-weight: 600;
            transition: all 0.3s;
        }

        .dark-mode-toggle:hover {
            transform: translateY(-2px);
            box-shadow: 0 4px 12px rgba(59, 130, 246, 0.4);
        }

        body.dark-mode .dark-mode-toggle {
            background: linear-gradient(135deg, #fbbf24 0%, #f59e0b 100%);
            color: #0f172a;
        }

        body.dark-mode .dark-mode-toggle:hover {
            box-shadow: 0 4px 12px rgba(251, 191, 36, 0.4);
        }

        .main-grid {
            display: grid;
            grid-template-columns: 600px 1fr;
            gap: 12px;
            margin-bottom: 12px;
        }

        @media (max-width: 1400px) {
            .main-grid {
                grid-template-columns: 1fr;
            }
        }

        .controls-panel {
            background: rgba(255, 255, 255, 0.98);
            border-radius: 12px;
            padding: 20px;
            box-shadow: 0 4px 20px rgba(0, 0, 0, 0.1);
        }

        .video-panel {
            background: rgba(255, 255, 255, 0.98);
            border-radius: 12px;
            padding: 20px;
            box-shadow: 0 4px 20px rgba(0, 0, 0, 0.1);
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            min-height: 680px;
            position: relative;
            overflow: hidden;
        }

        .logo-container {
            text-align: center;
        }

        .logo {
            font-size: 48px;
            font-weight: 800;
            background: linear-gradient(135deg, #1e40af 0%, #3b82f6 50%, #60a5fa 100%);
            background-size: 200% 200%;
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
            animation: shimmer 3s linear infinite;
            margin-bottom: 12px;
        }

        .logo-subtitle {
            font-size: 14px;
            color: #64748b;
            font-weight: 500;
        }

        .video-player-active {
            width: 100%;
            height: 100%;
        }

        .video-player-active iframe {
            width: 100%;
            height: 100%;
            border: none;
            border-radius: 8px;
        }

        .search-section {
            margin-bottom: 16px;
        }

        .search-label {
            font-size: 12px;
            font-weight: 600;
            color: #475569;
            margin-bottom: 6px;
            display: block;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }

        .search-input {
            width: 100%;
            padding: 12px 16px;
            border: 2px solid #e2e8f0;
            border-radius: 8px;
            font-size: 14px;
            font-family: 'Inter', sans-serif;
            transition: all 0.3s;
            background: white;
        }

        .search-input:focus {
            outline: none;
            border-color: #3b82f6;
            box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.1);
        }

        .filter-row {
            margin-bottom: 16px;
        }

        .badge-group {
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
            margin-top: 8px;
        }

        .badge {
            padding: 8px 14px;
            border-radius: 20px;
            font-size: 13px;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.2s;
            border: 2px solid #e2e8f0;
            background: white;
            color: #64748b;
            user-select: none;
        }

        .badge:hover {
            border-color: #3b82f6;
            transform: translateY(-1px);
        }

        .badge.active {
            background: linear-gradient(135deg, #1e40af 0%, #3b82f6 100%);
            color: white;
            border-color: transparent;
            box-shadow: 0 4px 12px rgba(59, 130, 246, 0.3);
        }

        .station-select {
            width: 100%;
            padding: 10px 14px;
            border: 2px solid #e2e8f0;
            border-radius: 8px;
            font-size: 13px;
            font-family: 'Inter', sans-serif;
            background: white;
            cursor: pointer;
            margin-top: 8px;
        }

        .station-select:focus {
            outline: none;
            border-color: #3b82f6;
        }

        .action-row {
            display: flex;
            gap: 10px;
            align-items: center;
            margin-top: 16px;
        }

        .scan-button {
            flex: 1;
            background: linear-gradient(135deg, #10b981 0%, #059669 100%);
            color: white;
            border: none;
            padding: 12px 20px;
            border-radius: 8px;
            font-size: 14px;
            font-weight: 700;
            cursor: pointer;
            transition: all 0.3s;
        }

        .scan-button:hover {
            transform: translateY(-2px);
            box-shadow: 0 6px 20px rgba(16, 185, 129, 0.4);
        }

        .timeline-select {
            padding: 10px 14px;
            border: 2px solid #e2e8f0;
            border-radius: 8px;
            font-size: 13px;
            font-family: 'Inter', sans-serif;
            background: white;
            cursor: pointer;
        }

        .stats-mini {
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 8px;
            margin-top: 16px;
            padding-top: 16px;
            border-top: 2px solid #e2e8f0;
        }

        .stat-mini {
            text-align: center;
        }

        .stat-mini-number {
            font-size: 20px;
            font-weight: 800;
            color: #1e40af;
        }

        .stat-mini-label {
            font-size: 9px;
            color: #64748b;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            margin-top: 2px;
        }

        .favorites-section {
            margin-top: 16px;
            padding-top: 16px;
            border-top: 2px solid #e2e8f0;
        }

        .favorites-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 10px;
        }

        .favorites-label {
            font-size: 12px;
            font-weight: 600;
            color: #475569;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }

        .save-favorite-btn {
            background: linear-gradient(135deg, #8b5cf6 0%, #7c3aed 100%);
            color: white;
            border: none;
            padding: 6px 12px;
            border-radius: 6px;
            font-size: 11px;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.3s;
        }

        .save-favorite-btn:hover {
            transform: translateY(-1px);
            box-shadow: 0 4px 12px rgba(139, 92, 246, 0.4);
        }

        .favorites-list {
            display: flex;
            flex-wrap: wrap;
            gap: 6px;
        }

        .favorite-item {
            padding: 6px 12px;
            border-radius: 12px;
            font-size: 11px;
            font-weight: 600;
            background: #f1f5f9;
            color: #475569;
            cursor: pointer;
            transition: all 0.2s;
            display: flex;
            align-items: center;
            gap: 6px;
        }

        .favorite-item:hover {
            background: #e0e7ff;
            color: #3b82f6;
        }

        .favorite-item.active {
            background: linear-gradient(135deg, #1e40af 0%, #3b82f6 100%);
            color: white;
        }

        .favorite-delete {
            background: rgba(239, 68, 68, 0.2);
            border: none;
            color: #ef4444;
            width: 16px;
            height: 16px;
            border-radius: 50%;
            cursor: pointer;
            font-size: 10px;
            display: flex;
            align-items: center;
            justify-content: center;
            transition: all 0.2s;
        }

        .favorite-delete:hover {
            background: #ef4444;
            color: white;
        }

        .results-section {
            background: rgba(255, 255, 255, 0.98);
            border-radius: 12px;
            padding: 20px;
            box-shadow: 0 4px 20px rgba(0, 0, 0, 0.1);
        }

        .results-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 16px;
        }

        .results-title {
            font-size: 16px;
            font-weight: 700;
            color: #1e293b;
        }

        .copy-btn {
            background: linear-gradient(135deg, #1e40af 0%, #3b82f6 100%);
            color: white;
            border: none;
            padding: 8px 14px;
            border-radius: 6px;
            font-size: 12px;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.3s;
        }

        .copy-btn:hover {
            transform: translateY(-1px);
            box-shadow: 0 4px 12px rgba(59, 130, 246, 0.4);
        }

        table {
            width: 100%;
            border-collapse: collapse;
        }

        th {
            background: linear-gradient(135deg, #1e40af 0%, #3b82f6 100%);
            color: white;
            padding: 12px;
            text-align: left;
            font-size: 11px;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }

        th:first-child {
            border-top-left-radius: 8px;
        }

        th:last-child {
            border-top-right-radius: 8px;
        }

        td {
            padding: 12px;
            border-bottom: 1px solid #e2e8f0;
            font-size: 12px;
            vertical-align: top;
        }

        tr:hover {
            background: #f8fafc;
        }

        .station-cell {
            font-weight: 700;
            color: #1e40af;
        }

        .market {
            font-size: 10px;
            color: #64748b;
            font-weight: 500;
        }

        .link-cell {
            display: flex;
            flex-direction: column;
            gap: 6px;
        }

        .story-link-btn,
        .video-link-btn {
            display: inline-flex;
            align-items: center;
            justify-content: center;
            padding: 6px 12px;
            border-radius: 6px;
            font-size: 11px;
            font-weight: 600;
            text-decoration: none;
            transition: all 0.2s;
            border: none;
            cursor: pointer;
            white-space: nowrap;
        }

        .story-link-btn {
            background: linear-gradient(135deg, #3b82f6 0%, #2563eb 100%);
            color: white !important;
            box-shadow: 0 2px 6px rgba(59, 130, 246, 0.3);
        }

        .story-link-btn:hover {
            transform: translateY(-1px);
            box-shadow: 0 4px 10px rgba(59, 130, 246, 0.4);
            color: white !important;
        }

        .video-link-btn {
            background: linear-gradient(135deg, #10b981 0%, #059669 100%);
            color: white !important;
            box-shadow: 0 2px 6px rgba(16, 185, 129, 0.3);
        }

        .video-link-btn:hover {
            transform: translateY(-1px);
            box-shadow: 0 4px 10px rgba(16, 185, 129, 0.4);
            color: white !important;
        }

        body.dark-mode .story-link-btn {
            background: linear-gradient(135deg, #60a5fa 0%, #3b82f6 100%);
            color: white !important;
        }

        body.dark-mode .video-link-btn {
            background: linear-gradient(135deg, #34d399 0%, #10b981 100%);
            color: white !important;
        }

        .why-matters-box {
            margin-top: 12px;
            padding: 12px;
            background: linear-gradient(135deg, rgba(251, 191, 36, 0.1) 0%, rgba(245, 158, 11, 0.1) 100%);
            border-left: 3px solid #f59e0b;
            border-radius: 6px;
            box-shadow: 0 2px 8px rgba(245, 158, 11, 0.15);
        }

        .why-matters-label {
            font-weight: 700;
            color: #d97706;
            font-size: 11px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            margin-bottom: 4px;
        }

        .why-matters-text {
            color: #b45309;
            font-style: italic;
            font-size: 12px;
            line-height: 1.5;
        }

        body.dark-mode .why-matters-box {
            background: linear-gradient(135deg, rgba(251, 191, 36, 0.15) 0%, rgba(245, 158, 11, 0.15) 100%);
            border-left-color: #fbbf24;
            box-shadow: 0 2px 8px rgba(251, 191, 36, 0.2);
        }

        body.dark-mode .why-matters-label {
            color: #fbbf24;
        }

        body.dark-mode .why-matters-text {
            color: #fcd34d;
        }

        .star-rating {
            display: inline-flex;
            align-items: center;
            gap: 2px;
            padding: 4px 10px;
            border-radius: 12px;
            font-size: 14px;
        }

        .star-5 {
            background: linear-gradient(135deg, #10b981 0%, #059669 100%);
            color: white;
        }

        .star-4 {
            background: linear-gradient(135deg, #3b82f6 0%, #2563eb 100%);
            color: white;
        }

        .star-3 {
            background: linear-gradient(135deg, #f59e0b 0%, #d97706 100%);
            color: white;
        }

        .star-2 {
            background: linear-gradient(135deg, #f97316 0%, #ea580c 100%);
            color: white;
        }

        .star-1 {
            background: linear-gradient(135deg, #94a3b8 0%, #64748b 100%);
            color: white;
        }

        .ai-badge {
            background: linear-gradient(135deg, #8b5cf6 0%, #7c3aed 100%);
            color: white;
            padding: 2px 6px;
            border-radius: 4px;
            font-size: 9px;
            font-weight: 700;
            margin-left: 4px;
        }

        .loading {
            text-align: center;
            padding: 40px;
            color: #64748b;
        }

        .spinner {
            border: 3px solid #e2e8f0;
            border-top: 3px solid #3b82f6;
            border-radius: 50%;
            width: 40px;
            height: 40px;
            animation: spin 0.8s linear infinite;
            margin: 0 auto 12px;
        }

        .no-results {
            text-align: center;
            padding: 60px 20px;
            color: #94a3b8;
        }

        .modal {
            display: none;
            position: fixed;
            z-index: 1000;
            left: 0;
            top: 0;
            width: 100%;
            height: 100%;
            background: rgba(0, 0, 0, 0.5);
            backdrop-filter: blur(5px);
        }

        .modal-content {
            background: white;
            margin: 10% auto;
            padding: 24px;
            border-radius: 12px;
            width: 90%;
            max-width: 400px;
            box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3);
        }

        .modal-header {
            font-size: 18px;
            font-weight: 700;
            color: #1e293b;
            margin-bottom: 16px;
        }

        .modal-input {
            width: 100%;
            padding: 10px 12px;
            border: 2px solid #e2e8f0;
            border-radius: 8px;
            font-size: 14px;
            font-family: 'Inter', sans-serif;
            margin-bottom: 16px;
        }

        .modal-input:focus {
            outline: none;
            border-color: #3b82f6;
        }

        .modal-buttons {
            display: flex;
            gap: 8px;
            justify-content: flex-end;
        }

        .modal-btn {
            padding: 8px 16px;
            border: none;
            border-radius: 6px;
            font-size: 13px;
            font-weight: 600;
            cursor: pointer;
        }

        .modal-btn-primary {
            background: linear-gradient(135deg, #1e40af 0%, #3b82f6 100%);
            color: white;
        }

        .modal-btn-secondary {
            background: #f1f5f9;
            color: #475569;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <div>
                <h1>📰 StoryScanner - NBC O&O Dashboard</h1>
                <div class="subtitle">Real-time affiliate story monitoring and AI analysis</div>
            </div>
            <div class="header-controls">
                <div class="zoom-control">
                    <span class="zoom-label">🔍 Text Size</span>
                    <input type="range" min="80" max="120" value="100" class="zoom-slider" id="zoomSlider" oninput="adjustZoom(this.value)">
                </div>
                <button class="dark-mode-toggle" onclick="toggleDarkMode()">🌙 Dark Mode</button>
            </div>
        </div>

        <div class="main-grid">
            <div class="controls-panel">
                <div class="search-section">
                    <label class="search-label">Search Stories</label>
                    <input type="text" class="search-input" id="searchInput" placeholder="Enter keywords (e.g., 'investigation', 'fraud', 'election')..." onkeyup="filterStories()">
                </div>

                <div class="filter-row">
                    <label class="search-label">Station</label>
                    <select class="station-select" id="stationFilter" onchange="filterStories()">
                        <option value="">All Stations</option>
                        <option value="WNBC">WNBC - New York</option>
                        <option value="WBTS">WBTS - Boston</option>
                        <option value="WCAU">WCAU - Philadelphia</option>
                        <option value="WRC">WRC - Washington DC</option>
                        <option value="WVIT">WVIT - Connecticut</option>
                        <option value="WTVJ">WTVJ - Miami</option>
                        <option value="WMAQ">WMAQ - Chicago</option>
                        <option value="KXAS">KXAS - Dallas-Fort Worth</option>
                        <option value="KNTV">KNTV - Bay Area</option>
                        <option value="KNSD">KNSD - San Diego</option>
                        <option value="KNBC">KNBC - Los Angeles</option>
                    </select>
                </div>

                <div class="filter-row">
                    <label class="search-label">Rating</label>
                    <div class="badge-group">
                        <div class="badge active" data-stars="5" onclick="toggleBadge(this, 'star')">⭐⭐⭐⭐⭐</div>
                        <div class="badge active" data-stars="4" onclick="toggleBadge(this, 'star')">⭐⭐⭐⭐</div>
                        <div class="badge active" data-stars="3" onclick="toggleBadge(this, 'star')">⭐⭐⭐</div>
                        <div class="badge" data-stars="2" onclick="toggleBadge(this, 'star')">⭐⭐</div>
                        <div class="badge" data-stars="1" onclick="toggleBadge(this, 'star')">⭐</div>
                    </div>
                </div>

                <div class="filter-row">
                    <label class="search-label">Video</label>
                    <div class="badge-group">
                        <div class="badge active" data-video="all" onclick="toggleBadge(this, 'video')">All Stories</div>
                        <div class="badge" data-video="yes" onclick="toggleBadge(this, 'video')">🎥 Has Video</div>
                        <div class="badge" data-video="no" onclick="toggleBadge(this, 'video')">📄 No Video</div>
                    </div>
                </div>

                <div class="filter-row">
                    <label class="search-label">Focused Search (Optional)</label>
                    <div class="badge-group">
                        <div class="badge" data-type="investigative" onclick="toggleBadge(this, 'type')">🔍 Investigative</div>
                        <div class="badge" data-type="consumer" onclick="toggleBadge(this, 'type')">💰 Consumer</div>
                        <div class="badge" data-type="health" onclick="toggleBadge(this, 'type')">🏥 Health</div>
                        <div class="badge" data-type="exclusive" onclick="toggleBadge(this, 'type')">⭐ Exclusive</div>
                        <div class="badge" data-type="crime" onclick="toggleBadge(this, 'type')">🚨 Crime</div>
                        <div class="badge" data-type="politics" onclick="toggleBadge(this, 'type')">🏛️ Politics</div>
                    </div>
                </div>

                <div class="filter-row">
                    <label class="search-label">Stories to Return</label>
                    <div class="badge-group">
                        <div class="badge" data-limit="10" onclick="toggleBadge(this, 'limit')">10</div>
                        <div class="badge" data-limit="20" onclick="toggleBadge(this, 'limit')">20</div>
                        <div class="badge active" data-limit="30" onclick="toggleBadge(this, 'limit')">30</div>
                    </div>
                </div>

                <div class="action-row">
                    <button class="scan-button" onclick="rescanStories()">🔄 Re-Scan Now</button>
                    <select class="timeline-select" id="timelineFilter" onchange="updateTimeline()">
                        <option value="12">12 hours</option>
                        <option value="24">24 hours</option>
                        <option value="48" selected>48 hours</option>
                        <option value="72">72 hours</option>
                        <option value="168">7 days</option>
                    </select>
                </div>

                <div class="stats-mini">
                    <div class="stat-mini">
                        <div class="stat-mini-number" id="totalStories">0</div>
                        <div class="stat-mini-label">Total</div>
                    </div>
                    <div class="stat-mini">
                        <div class="stat-mini-number" id="stationsCount">0</div>
                        <div class="stat-mini-label">Stations</div>
                    </div>
                    <div class="stat-mini">
                        <div class="stat-mini-number" id="videoCount">0</div>
                        <div class="stat-mini-label">Video</div>
                    </div>
                    <div class="stat-mini">
                        <div class="stat-mini-number" id="lastScan">Never</div>
                        <div class="stat-mini-label">Last Scan</div>
                    </div>
                </div>

                <div class="favorites-section">
                    <div class="favorites-header">
                        <span class="favorites-label">⭐ Saved Searches (0/10)</span>
                        <button class="save-favorite-btn" onclick="saveFavorite()">💾 Save</button>
                    </div>
                    <div class="favorites-list" id="favoritesList">
                        <span style="font-size: 11px; color: #94a3b8;">No saved searches</span>
                    </div>
                </div>
            </div>

            <div class="video-panel" id="videoPanel">
                <div class="logo-container">
                    <div class="logo">StoryScanner</div>
                    <div class="logo-subtitle">AI-Powered Story Analysis</div>
                </div>
            </div>
        </div>

        <div class="results-section">
            <div class="results-header">
                <div class="results-title" id="resultsTitle">📋 0 Stories Found</div>
                <button class="copy-btn" onclick="copyTableToClipboard()">📋 Copy Table</button>
            </div>
            <div id="storiesTable">
                <div class="loading">
                    <div class="spinner"></div>
                    <p>Click "Re-Scan Now" to load stories...</p>
                </div>
            </div>
        </div>
    </div>

    <!-- Save Favorite Modal -->
    <div id="saveFavoriteModal" class="modal">
        <div class="modal-content">
            <div class="modal-header">💾 Save Search as Favorite</div>
            <input type="text" id="favoriteNameInput" class="modal-input" placeholder="Enter a name (e.g., 'NY Investigations')" maxlength="30">
            <div class="modal-buttons">
                <button class="modal-btn modal-btn-secondary" onclick="closeSaveFavoriteModal()">Cancel</button>
                <button class="modal-btn modal-btn-primary" onclick="confirmSaveFavorite()">Save</button>
            </div>
        </div>
    </div>

    <script>
        let allStoriesData = [];
        let currentFilteredStories = [];
        let favorites = [];
        let activeFavorite = null;
        let storyLimit = 30;
        let timelineHours = 48;
        let currentVideoStory = null;

        window.onload = function() {
            loadStories();
            loadFavorites();

            // Restore zoom level
            const savedZoom = localStorage.getItem('zoomLevel');
            if (savedZoom) {
                document.getElementById('zoomSlider').value = savedZoom;
                adjustZoom(savedZoom);
            }
        };

        function toggleBadge(element, type) {
            if (type === 'video' || type === 'limit') {
                // Single selection
                document.querySelectorAll(`[data-${type}]`).forEach(b => b.classList.remove('active'));
                element.classList.add('active');
            } else {
                // Multiple selection
                element.classList.toggle('active');
            }

            if (type === 'limit') {
                storyLimit = parseInt(element.dataset.limit);
            }

            filterStories();
        }

        function loadStories() {
            fetch('/api/stories')
                .then(response => response.json())
                .then(data => {
                    allStoriesData = data.stories;
                    updateStats(data);
                    filterStories();
                })
                .catch(error => console.error('Error loading stories:', error));
        }

        function filterStories() {
            const searchTerm = document.getElementById('searchInput').value.toLowerCase();
            const stationFilter = document.getElementById('stationFilter').value;

            // Get active star ratings
            const selectedStars = [];
            document.querySelectorAll('[data-stars].active').forEach(b => {
                selectedStars.push(parseInt(b.dataset.stars));
            });

            // Get video filter
            const videoFilter = document.querySelector('[data-video].active')?.dataset.video || 'all';

            // Get active story types
            const selectedTypes = [];
            document.querySelectorAll('[data-type].active').forEach(b => {
                selectedTypes.push(b.dataset.type);
            });

            let filtered = allStoriesData.filter(story => {
                const matchesSearch = searchTerm === '' ||
                    story.title.toLowerCase().includes(searchTerm) ||
                    story.description.toLowerCase().includes(searchTerm);

                const matchesStation = stationFilter === '' || story.station === stationFilter;
                const storyStars = story.stars || 3;
                const matchesStars = selectedStars.length === 0 || selectedStars.includes(storyStars);
                const matchesVideo = videoFilter === 'all' ||
                    (videoFilter === 'yes' && story.has_video) ||
                    (videoFilter === 'no' && !story.has_video);

                return matchesSearch && matchesStation && matchesStars && matchesVideo;
            });

            // Sort by stars (descending)
            filtered.sort((a, b) => {
                if (a.has_video && !b.has_video) return -1;
                if (!a.has_video && b.has_video) return 1;
                const aStars = a.stars || 3;
                const bStars = b.stars || 3;
                return bStars - aStars;
            });

            displayStories(filtered);
        }

        function displayStories(stories) {
            currentFilteredStories = stories;
            document.getElementById('resultsTitle').textContent = `📋 ${stories.length} Stories Found`;

            if (stories.length === 0) {
                document.getElementById('storiesTable').innerHTML = `
                    <div class="no-results">
                        <div style="font-size: 48px; margin-bottom: 12px;">🔍</div>
                        <p>No stories match your filters</p>
                    </div>
                `;
                return;
            }

            let html = `
                <table>
                    <thead>
                        <tr>
                            <th>Station</th>
                            <th>Published</th>
                            <th>Story Summary</th>
                            <th>Link</th>
                            <th>Video</th>
                            <th>Rating</th>
                        </tr>
                    </thead>
                    <tbody>
            `;

            stories.forEach((story, index) => {
                const videoText = story.has_video ? (story.video_duration || 'YES') : 'NO';
                const nationalReason = story.national_interest_reason || '';

                // Create summary with golden "Why it Matters" box
                const summaryHTML = nationalReason
                    ? `${story.description}<div class="why-matters-box"><div class="why-matters-label">✨ Why it Matters</div><div class="why-matters-text">${nationalReason}</div></div>`
                    : story.description;

                const stars = story.stars || 3;
                const starDisplay = '⭐'.repeat(stars);
                const aiAnalyzed = story.ai_analyzed || false;
                const aiBadge = aiAnalyzed ? '<span class="ai-badge">AI</span>' : '';

                // Create styled buttons for links
                const videoButton = story.has_video
                    ? `<button class="video-link-btn" onclick="playVideo(currentFilteredStories[${index}]); return false;">🎬 Watch in Scanner</button>`
                    : '';

                html += `
                    <tr>
                        <td class="station-cell">
                            ${story.station}<br>
                            <span class="market">${story.market}</span>
                        </td>
                        <td>${story.published}</td>
                        <td>${summaryHTML}</td>
                        <td class="link-cell">
                            <a href="${story.url}" target="_blank" class="story-link-btn">📄 Story Link</a>
                            ${videoButton}
                        </td>
                        <td>${videoText}</td>
                        <td><span class="star-rating star-${stars}">${starDisplay}</span>${aiBadge}</td>
                    </tr>
                `;
            });

            html += `</tbody></table>`;
            document.getElementById('storiesTable').innerHTML = html;
        }

        function playVideo(story) {
            if (!story.has_video) {
                alert('This story does not have a video.');
                return;
            }

            // Prevent default behavior and stop event propagation
            event?.preventDefault();
            event?.stopPropagation();

            currentVideoStory = story;
            const videoPanel = document.getElementById('videoPanel');

            videoPanel.innerHTML = `
                <div style="position: relative; width: 100%; height: 100%; display: flex; flex-direction: column;">
                    <div style="display: flex; justify-content: space-between; align-items: center; padding: 12px; background: linear-gradient(135deg, #1e40af 0%, #3b82f6 100%); border-radius: 8px 8px 0 0;">
                        <div style="color: white; font-size: 14px; font-weight: 600;">
                            ${story.station} - ${story.title.substring(0, 50)}${story.title.length > 50 ? '...' : ''}
                        </div>
                        <button onclick="closeVideo()" style="background: rgba(255,255,255,0.2); color: white; border: none; width: 28px; height: 28px; border-radius: 50%; cursor: pointer; font-size: 18px; display: flex; align-items: center; justify-content: center; transition: all 0.2s;">×</button>
                    </div>
                    <div style="flex: 1; position: relative; background: #000;">
                        <iframe src="${story.url}" style="width: 100%; height: 100%; border: none;" allowfullscreen allow="autoplay; fullscreen; picture-in-picture" sandbox="allow-same-origin allow-scripts allow-popups allow-forms"></iframe>
                    </div>
                    <div style="padding: 12px; background: rgba(30, 41, 59, 0.95); border-radius: 0 0 8px 8px; color: #e2e8f0; font-size: 12px;">
                        <div style="margin-bottom: 6px;"><strong>Description:</strong> ${story.description}</div>
                        <div style="display: flex; gap: 12px; font-size: 11px; color: #94a3b8;">
                            <span>📅 ${story.published}</span>
                            ${story.video_duration ? `<span>⏱️ ${story.video_duration}</span>` : ''}
                        </div>
                    </div>
                </div>
            `;
        }

        function closeVideo() {
            const videoPanel = document.getElementById('videoPanel');
            videoPanel.innerHTML = `
                <div class="logo-container">
                    <div class="logo">StoryScanner</div>
                    <div class="logo-subtitle">AI-Powered Story Analysis</div>
                </div>
            `;
            currentVideoStory = null;
        }

        function updateStats(data) {
            document.getElementById('totalStories').textContent = data.total_stories;
            document.getElementById('stationsCount').textContent = data.stations_count;
            document.getElementById('videoCount').textContent = data.video_count;
            document.getElementById('lastScan').textContent = data.last_scan;
        }

        function updateTimeline() {
            timelineHours = parseInt(document.getElementById('timelineFilter').value);
        }

        function adjustZoom(value) {
            // Apply zoom to the entire container
            const container = document.querySelector('.container');
            const zoomLevel = value / 100;
            container.style.transform = `scale(${zoomLevel})`;
            container.style.transformOrigin = 'top center';

            // Save preference
            localStorage.setItem('zoomLevel', value);
        }

        function rescanStories() {
            document.getElementById('storiesTable').innerHTML = `
                <div class="loading">
                    <div class="spinner"></div>
                    <p>Scanning NBC affiliate sites...</p>
                </div>
            `;

            const selectedTypes = [];
            document.querySelectorAll('[data-type].active').forEach(b => {
                selectedTypes.push(b.dataset.type);
            });

            let queryParams = `limit=${storyLimit}&timeline=${timelineHours}`;
            if (selectedTypes.length > 0) {
                queryParams += `&types=${selectedTypes.join(',')}`;
            }

            fetch(`/api/scan?${queryParams}`, { method: 'POST' })
                .then(response => response.json())
                .then(data => {
                    allStoriesData = data.stories;
                    updateStats(data);
                    filterStories();
                })
                .catch(error => {
                    console.error('Error scanning stories:', error);
                    document.getElementById('storiesTable').innerHTML = `
                        <div class="no-results">
                            <p>Error scanning stories. Please try again.</p>
                        </div>
                    `;
                });
        }

        function copyTableToClipboard() {
            const plainText = currentFilteredStories.map(story => {
                const videoText = story.has_video ? (story.video_duration || 'YES') : 'NO';
                const stars = story.stars || 3;
                return `${story.station}\\t${story.market}\\t${story.published}\\t${story.description}\\t${story.url}\\t${videoText}\\t${stars} stars`;
            }).join('\\n');

            navigator.clipboard.writeText(plainText).then(() => {
                const btn = event.target;
                const originalText = btn.textContent;
                btn.textContent = '✓ Copied!';
                setTimeout(() => btn.textContent = originalText, 2000);
            });
        }

        function loadFavorites() {
            const saved = localStorage.getItem('searchFavorites');
            if (saved) {
                favorites = JSON.parse(saved);
            }
            renderFavorites();
        }

        function renderFavorites() {
            const favoritesListEl = document.getElementById('favoritesList');
            const favoritesLabel = document.querySelector('.favorites-label');

            if (!favoritesListEl || !favoritesLabel) return;

            favoritesLabel.textContent = `⭐ Saved Searches (${favorites.length}/10)`;

            if (favorites.length === 0) {
                favoritesListEl.innerHTML = '<span style="font-size: 11px; color: #94a3b8;">No saved searches</span>';
                return;
            }

            favoritesListEl.innerHTML = favorites.map(fav => `
                <div class="favorite-item ${activeFavorite === fav.id ? 'active' : ''}" onclick="loadFavorite('${fav.id}')">
                    ${fav.name}
                    <button class="favorite-delete" onclick="deleteFavorite(event, '${fav.id}')">×</button>
                </div>
            `).join('');
        }

        function saveFavorite() {
            if (favorites.length >= 10) {
                alert('You can only save up to 10 favorites.');
                return;
            }

            document.getElementById('saveFavoriteModal').style.display = 'block';
            document.getElementById('favoriteNameInput').value = '';
            document.getElementById('favoriteNameInput').focus();
        }

        function closeSaveFavoriteModal() {
            document.getElementById('saveFavoriteModal').style.display = 'none';
        }

        function confirmSaveFavorite() {
            const name = document.getElementById('favoriteNameInput').value.trim();
            if (!name) {
                alert('Please enter a name.');
                return;
            }

            const newFavorite = {
                id: 'fav_' + Date.now(),
                name: name,
                createdAt: new Date().toISOString()
            };

            favorites.push(newFavorite);
            localStorage.setItem('searchFavorites', JSON.stringify(favorites));

            closeSaveFavoriteModal();
            renderFavorites();
        }

        function loadFavorite(favoriteId) {
            activeFavorite = favoriteId;
            renderFavorites();
        }

        function deleteFavorite(event, favoriteId) {
            event.stopPropagation();
            if (!confirm('Delete this saved search?')) return;

            favorites = favorites.filter(f => f.id !== favoriteId);
            localStorage.setItem('searchFavorites', JSON.stringify(favorites));

            if (activeFavorite === favoriteId) {
                activeFavorite = null;
            }

            renderFavorites();
        }

        function toggleDarkMode() {
            document.body.classList.toggle('dark-mode');

            const button = document.querySelector('.dark-mode-toggle');
            if (document.body.classList.contains('dark-mode')) {
                button.textContent = '☀️ Light Mode';
                localStorage.setItem('darkMode', 'enabled');
            } else {
                button.textContent = '🌙 Dark Mode';
                localStorage.setItem('darkMode', 'disabled');
            }
        }

        // Check for saved dark mode preference on page load
        window.addEventListener('DOMContentLoaded', (event) => {
            const darkMode = localStorage.getItem('darkMode');
            if (darkMode === 'enabled') {
                document.body.classList.add('dark-mode');
                const button = document.querySelector('.dark-mode-toggle');
                if (button) button.textContent = '☀️ Light Mode';
            }
        });

        window.onclick = function(event) {
            if (event.target.id === 'saveFavoriteModal') {
                closeSaveFavoriteModal();
            }
        }
    </script>
</body>
</html>
"""

def story_to_dict(story):
    """Convert Story object to dictionary for JSON serialization."""
    return {
        'station': story.station,
        'market': story.market,
        'title': story.title,
        'description': story.description[:200] + '...' if len(story.description) > 200 else story.description,
        'url': story.url,
        'published': story.published.strftime('%Y-%m-%d %H:%M ET') if story.published else 'Unknown',
        'has_video': story.has_video,
        'video_duration': story.video_duration,
        'grade': story.grade,
        'byline': story.byline,
        'section': story.section,
        'story_type': story.story_type if hasattr(story, 'story_type') else 'other',
        'national_interest_reason': story.national_interest_reason if hasattr(story, 'national_interest_reason') else '',
        'national_appeal': story.national_appeal if hasattr(story, 'national_appeal') else 0
    }

@app.route('/')
def index():
    """Render the main dashboard."""
    return render_template_string(HTML_TEMPLATE)

@app.route('/api/stories')
def get_stories():
    """Get current stories from cache."""
    global all_stories, last_scan_time

    if not all_stories:
        return jsonify({
            'stories': [],
            'total_stories': 0,
            'stations_count': 0,
            'video_count': 0,
            'last_scan': 'Never'
        })

    # Format stories for JSON
    formatted_stories = []
    stations = set()
    video_count = 0

    for story in all_stories:
        stations.add(story.station)
        if story.has_video:
            video_count += 1

        formatted_stories.append({
            'station': story.station,
            'market': story.market,
            'title': story.title,
            'description': story.description[:200] + '...' if len(story.description) > 200 else story.description,
            'url': story.url,
            'published': story.published.strftime('%Y-%m-%d %H:%M ET') if story.published else 'Unknown',
            'has_video': story.has_video,
            'video_duration': story.video_duration,
            'grade': story.grade,
            'stars': story.stars if hasattr(story, 'stars') else 3,
            'ai_analyzed': story.ai_analyzed if hasattr(story, 'ai_analyzed') else False,
            'national_interest_reason': story.national_interest_reason,
            'national_appeal': story.national_appeal
        })

    return jsonify({
        'stories': formatted_stories,
        'total_stories': len(all_stories),
        'stations_count': len(stations),
        'video_count': video_count,
        'last_scan': last_scan_time.strftime('%H:%M ET') if last_scan_time else 'Never'
    })

@app.route('/api/scan', methods=['POST'])
def scan_stories():
    """Trigger a new scan of all stations."""
    global scanner, all_stories, last_scan_time, scan_history

    # Get parameters from query string
    limit = request.args.get('limit', default=20, type=int)
    timeline_hours = request.args.get('timeline', default=48, type=int)
    types_param = request.args.get('types', default='', type=str)

    # Parse story types
    story_types = [t.strip() for t in types_param.split(',') if t.strip()] if types_param else []

    # Cap at 50 max stories
    limit = min(limit, 50)

    if story_types:
        print(f"\n🔄 Starting focused scan for: {', '.join(story_types)} (requesting {limit} stories within {timeline_hours} hours)...")
    else:
        print(f"\n🔄 Starting new scan (requesting {limit} stories within {timeline_hours} hours)...")

    scanner = StoryScanner(max_rows=limit * 2, min_distinct_stations=11, timeline_hours=timeline_hours, story_types=story_types)

    # Run the scan
    scanner.collect_stories()
    scanner.filter_stories()
    scanner.assess_and_grade()
    all_stories = scanner.select_and_format()

    # Truncate to requested limit
    all_stories = all_stories[:limit]

    last_scan_time = datetime.now(pytz.timezone('America/New_York'))

    print(f"✅ Scan complete: {len(all_stories)} stories returned (limit: {limit})")

    # Format for JSON response
    return get_stories()

def open_browser():
    """Open the browser after a short delay."""
    import time
    time.sleep(1.5)
    webbrowser.open('http://localhost:5001')

def main():
    """Start the web server."""
    print("="*80)
    print("StoryScanner Web Interface Starting...")
    print("="*80)
    print("\n📱 Opening dashboard in your browser...")
    print("🌐 URL: http://localhost:5001")
    print("\n⌨️  Press Ctrl+C to stop the server\n")

    # Open browser in a separate thread
    threading.Thread(target=open_browser, daemon=True).start()

    # Start Flask server
    # For local development
    port = int(os.environ.get('PORT', 5001))
    host = os.environ.get('HOST', '127.0.0.1')
    app.run(debug=False, host=host, port=port, threaded=True)

if __name__ == '__main__':
    main()
