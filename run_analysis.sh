#!/bin/bash
cd /Users/madrt/job-search-agent
exec /Users/madrt/job-search-agent/venv/bin/python full_analysis.py >> /Users/madrt/job-search-agent/analysis.log 2>&1
