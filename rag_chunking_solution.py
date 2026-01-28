"""
RAG Parent-Child Chunking Solution
===================================
This solution implements a flexible chunking strategy for RAG systems
that supports both paragraph-level and full document processing.
"""

import re
from typing import List, Dict, Tuple
from dataclasses import dataclass
from enum import Enum


class ChunkMode(Enum):
    """Defines the chunking mode for the RAG system"""
    PARAGRAPH = "paragraph"
    FULL_DOC = "full_doc"


@dataclass
class Chunk:
    """Represents a text chunk with metadata"""
    chunk_id: str
    content: str
    parent_id: str = None
    chunk_type: str = "child"  # 'parent' or 'child'
    start_char: int = 0
    end_char: int = 0
    
    def __repr__(self):
        return f"Chunk(id={self.chunk_id}, type={self.chunk_type}, length={len(self.content)})"


class RAGChunker:
    """
    Handles document chunking for RAG systems with parent-child strategy
    """
    
    def __init__(self, chunk_mode: ChunkMode = ChunkMode.PARAGRAPH, 
                 child_chunk_size: int = 1024, 
                 delimiter: str = "\n\n"):
        """
        Initialize the RAG Chunker
        
        Args:
            chunk_mode: Either PARAGRAPH or FULL_DOC
            child_chunk_size: Maximum size for child chunks (retrieval chunks)
            delimiter: Delimiter for splitting text (default: double newline for paragraphs)
        """
        self.chunk_mode = chunk_mode
        self.child_chunk_size = child_chunk_size
        self.delimiter = delimiter
        
    def load_markdown(self, file_path: str) -> str:
        """Load markdown content from file"""
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
    
    def preprocess_text(self, text: str) -> str:
        """
        Apply text preprocessing rules
        - Remove consecutive spaces, newlines, tabs
        - Remove URLs and email addresses
        """
        # Replace consecutive spaces, newlines, tabs
        text = re.sub(r'[ \t]+', ' ', text)
        text = re.sub(r'\n{3,}', '\n\n', text)
        
        # Remove URLs
        text = re.sub(r'https?://\S+|www\.\S+', '', text)
        
        # Remove email addresses
        text = re.sub(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', '', text)
        
        return text.strip()
    
    def split_into_paragraphs(self, text: str) -> List[str]:
        """Split text into paragraphs based on delimiter"""
        paragraphs = text.split(self.delimiter)
        return [p.strip() for p in paragraphs if p.strip()]
    
    def create_child_chunks(self, parent_text: str, parent_id: str) -> List[Chunk]:
        """
        Create child chunks from parent text based on child_chunk_size
        """
        child_chunks = []
        words = parent_text.split()
        current_chunk = []
        current_length = 0
        chunk_counter = 1
        
        for word in words:
            word_length = len(word) + 1  # +1 for space
            
            if current_length + word_length > self.child_chunk_size and current_chunk:
                # Create chunk
                chunk_text = ' '.join(current_chunk)
                chunk = Chunk(
                    chunk_id=f"{parent_id}_child_{chunk_counter}",
                    content=chunk_text,
                    parent_id=parent_id,
                    chunk_type="child"
                )
                child_chunks.append(chunk)
                
                # Reset for next chunk
                current_chunk = [word]
                current_length = word_length
                chunk_counter += 1
            else:
                current_chunk.append(word)
                current_length += word_length
        
        # Add remaining words as final chunk
        if current_chunk:
            chunk_text = ' '.join(current_chunk)
            chunk = Chunk(
                chunk_id=f"{parent_id}_child_{chunk_counter}",
                content=chunk_text,
                parent_id=parent_id,
                chunk_type="child"
            )
            child_chunks.append(chunk)
        
        return child_chunks
    
    def process_document(self, text: str) -> Tuple[List[Chunk], List[Chunk]]:
        """
        Process document and return parent and child chunks
        
        Returns:
            Tuple of (parent_chunks, child_chunks)
        """
        # Preprocess text
        processed_text = self.preprocess_text(text)
        
        parent_chunks = []
        all_child_chunks = []
        
        if self.chunk_mode == ChunkMode.PARAGRAPH:
            # Split into paragraphs, each paragraph is a parent chunk
            paragraphs = self.split_into_paragraphs(processed_text)
            
            for idx, paragraph in enumerate(paragraphs, 1):
                parent_id = f"parent_para_{idx}"
                
                # Create parent chunk
                parent_chunk = Chunk(
                    chunk_id=parent_id,
                    content=paragraph,
                    chunk_type="parent"
                )
                parent_chunks.append(parent_chunk)
                
                # Create child chunks from this paragraph
                child_chunks = self.create_child_chunks(paragraph, parent_id)
                all_child_chunks.extend(child_chunks)
        
        elif self.chunk_mode == ChunkMode.FULL_DOC:
            # Entire document is the parent chunk
            parent_id = "parent_fulldoc_1"
            parent_chunk = Chunk(
                chunk_id=parent_id,
                content=processed_text,
                chunk_type="parent"
            )
            parent_chunks.append(parent_chunk)
            
            # Create child chunks from entire document
            child_chunks = self.create_child_chunks(processed_text, parent_id)
            all_child_chunks.extend(child_chunks)
        
        return parent_chunks, all_child_chunks
    
    def print_chunks(self, chunks: List[Chunk], max_display: int = 5):
        """Print chunks with formatting"""
        print(f"\n{'='*80}")
        print(f"Displaying {min(max_display, len(chunks))} of {len(chunks)} chunks")
        print(f"{'='*80}\n")
        
        for i, chunk in enumerate(chunks[:max_display], 1):
            print(f"Chunk #{i}")
            print(f"ID: {chunk.chunk_id}")
            print(f"Type: {chunk.chunk_type}")
            if chunk.parent_id:
                print(f"Parent ID: {chunk.parent_id}")
            print(f"Length: {len(chunk.content)} characters")
            print(f"Content Preview (first 200 chars):")
            print(f"{chunk.content[:200]}...")
            print(f"{'-'*80}\n")


def main():
    """
    Main entry point for the RAG chunking system
    """
    
    # Configuration
    MARKDOWN_FILE = "sample_document.md"
    CHUNK_MODE = ChunkMode.PARAGRAPH  # Change to ChunkMode.FULL_DOC for full document mode
    CHILD_CHUNK_SIZE = 1024  # Maximum characters per child chunk
    DELIMITER = "\n\n"  # Delimiter for paragraph splitting
    
    print("="*80)
    print("RAG PARENT-CHILD CHUNKING SYSTEM")
    print("="*80)
    print(f"\nConfiguration:")
    print(f"  - Chunk Mode: {CHUNK_MODE.value}")
    print(f"  - Child Chunk Size: {CHILD_CHUNK_SIZE} characters")
    print(f"  - Delimiter: {repr(DELIMITER)}")
    print(f"  - Input File: {MARKDOWN_FILE}")
    
    # Initialize chunker
    chunker = RAGChunker(
        chunk_mode=CHUNK_MODE,
        child_chunk_size=CHILD_CHUNK_SIZE,
        delimiter=DELIMITER
    )
    
    try:
        # Load and process document
        print(f"\nLoading document...")
        document_text = chunker.load_markdown(MARKDOWN_FILE)
        print(f"Document loaded: {len(document_text)} characters")
        
        print(f"\nProcessing document with {CHUNK_MODE.value} mode...")
        parent_chunks, child_chunks = chunker.process_document(document_text)
        
        # Print statistics
        print(f"\nProcessing Complete!")
        print(f"  - Parent Chunks Created: {len(parent_chunks)}")
        print(f"  - Child Chunks Created: {len(child_chunks)}")
        
        # Display first 5 child chunks (these are used for retrieval)
        print(f"\n{'='*80}")
        print("CHILD CHUNKS (Used for Retrieval)")
        print(f"{'='*80}")
        chunker.print_chunks(child_chunks, max_display=5)
        
        # Optionally display parent chunks
        if len(parent_chunks) <= 5:
            print(f"\n{'='*80}")
            print("PARENT CHUNKS (Used for Context)")
            print(f"{'='*80}")
            chunker.print_chunks(parent_chunks, max_display=5)
        
    except FileNotFoundError:
        print(f"\nError: File '{MARKDOWN_FILE}' not found.")
        print("Please create a sample markdown file or update the MARKDOWN_FILE path.")
    except Exception as e:
        print(f"\nError: {str(e)}")


if __name__ == "__main__":
    main()
